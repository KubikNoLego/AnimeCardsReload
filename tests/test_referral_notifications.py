"""Тесты уведомлений реферальных наград и разбора deep link-параметра."""

import logging

import pytest
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.methods import SendMessage
from aiogram.types import ErrorEvent, Update

from animecards.backend.bot.handlers.start import _extract_referrer_id
from animecards.backend.bot.services import referral as referral_module
from animecards.backend.bot.services.referral import ReferralNotifier
from animecards.backend.bot.utils.dispatcher import log_unhandled_error
from animecards.backend.services.referralservice import ReferralReward

_METHOD = SendMessage(chat_id=1, text="x")


def _reward(amount: int = 350, cards: int = 20) -> ReferralReward:
    return ReferralReward(
        referrer_id=1,
        invitee_id=2,
        amount=amount,
        cards_required=cards,
        balance=amount,
    )


class _FakeBot:
    """Дак-тип Bot: либо бросает заданные ошибки, либо записывает отправку."""

    def __init__(self, errors: list[Exception] | None = None) -> None:
        self._errors = list(errors or [])
        self.sent: list[tuple[int, str, str | None]] = []

    async def send_message(
        self, chat_id: int, text: str, parse_mode: str | None = None
    ) -> None:
        if self._errors:
            raise self._errors.pop(0)
        self.sent.append((chat_id, text, parse_mode))


@pytest.fixture(autouse=True)
def _fast_retries(monkeypatch):
    """Убирает задержки повторов, чтобы тесты не ждали реально."""
    monkeypatch.setattr(referral_module, "_NOTIFY_DELAYS", (0.0, 0.0))


# ---------------------------------------------------------------------------
# Доставка уведомлений
# ---------------------------------------------------------------------------


async def test_notifier_sends_reward_message():
    """Уведомление содержит сумму и порог карт из результата операции."""
    bot = _FakeBot()

    await ReferralNotifier(bot).send_reward(_reward(amount=500, cards=15))

    assert len(bot.sent) == 1
    chat_id, text, parse_mode = bot.sent[0]
    assert chat_id == 1
    assert parse_mode == "HTML"
    assert "500" in text
    assert "15" in text


async def test_notifier_retries_on_api_error_then_succeeds():
    """При временных ошибках Telegram выполняются повторные попытки."""
    bot = _FakeBot(
        errors=[
            TelegramAPIError(_METHOD, "temporary"),
            TelegramAPIError(_METHOD, "temporary"),
        ]
    )

    await ReferralNotifier(bot).send_reward(_reward())

    assert len(bot.sent) == 1  # успех после двух неудачных попыток


async def test_notifier_gives_up_after_attempts_without_raising():
    """Полный провал доставки не выбрасывает исключение наружу."""
    bot = _FakeBot(
        errors=[TelegramAPIError(_METHOD, "down")] * referral_module._NOTIFY_ATTEMPTS
    )

    await ReferralNotifier(bot).send_reward(_reward())

    assert bot.sent == []


async def test_notifier_blocked_user_is_not_retried():
    """Заблокировавший бот пользователь не получает повторных попыток."""
    bot = _FakeBot(errors=[TelegramForbiddenError(_METHOD, "blocked the bot")])

    await ReferralNotifier(bot).send_reward(_reward())

    assert bot.sent == []


async def test_notifier_unexpected_error_is_swallowed():
    """Неожиданные ошибки логируются и не прерывают обработку."""
    bot = _FakeBot(errors=[ValueError("boom")])

    await ReferralNotifier(bot).send_reward(_reward())

    assert bot.sent == []


# ---------------------------------------------------------------------------
# Разбор deep link-параметра /start
# ---------------------------------------------------------------------------


def test_extract_referrer_id_parses_referral_param():
    assert _extract_referrer_id("/start ref_123") == 123
    assert _extract_referrer_id("/start@AnimeCardsBot ref_456") == 456


def test_extract_referrer_id_without_param():
    assert _extract_referrer_id("/start") is None
    assert _extract_referrer_id(None) is None
    assert _extract_referrer_id("") is None


def test_extract_referrer_id_ignores_other_params():
    """Чужие deep link-параметры не считаются реферальными."""
    assert _extract_referrer_id("/start other_123") is None
    assert _extract_referrer_id("/start ref_abc") is None  # некорректный параметр
    assert _extract_referrer_id("/start ref_") is None


# ---------------------------------------------------------------------------
# Логирование необработанных ошибок обновлений
# ---------------------------------------------------------------------------


async def test_log_unhandled_error_logs_traceback(caplog):
    event = ErrorEvent(
        update=Update(update_id=42),
        exception=ValueError("boom"),
    )

    with caplog.at_level(logging.ERROR):
        await log_unhandled_error(event)

    assert "42" in caplog.text
    assert "ValueError: boom" in caplog.text
