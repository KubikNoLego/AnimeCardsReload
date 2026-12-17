"""Лёгкие тесты UI-хелперов обработчиков арены (без сети и Telegram)."""

from typing import cast

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import EditMessageText
from aiogram.types import Message

from animecards.backend.bot.handlers.pvp import _safe_edit
from animecards.backend.bot.messages import pvp
from animecards.database.models import SeasonResult
from animecards.schemas.pvp import SeasonRewardSummary

# Реальный объект метода достаточен для конструктора TelegramBadRequest;
# обработчик сопоставляет только текст ошибки.
_EDIT_METHOD = EditMessageText(chat_id=1, message_id=1, text="x")


def _bad_request(message: str) -> TelegramBadRequest:
    return TelegramBadRequest(method=_EDIT_METHOD, message=message)


class _FakeMessage:
    """Дак-тип Message: отслеживает вызовы edit/answer."""

    def __init__(self, edit_error: Exception | None = None) -> None:
        self._edit_error = edit_error
        self.edited: str | None = None
        self.answered: str | None = None

    async def edit_text(
        self, text: str, parse_mode: str | None = None, reply_markup=None
    ) -> None:
        if self._edit_error is not None:
            raise self._edit_error
        self.edited = text

    async def answer(
        self, text: str, parse_mode: str | None = None, reply_markup=None
    ) -> None:
        self.answered = text


async def test_safe_edit_edits_bot_message() -> None:
    message = cast(Message, _FakeMessage())

    await _safe_edit(message, "текст")

    assert message.edited == "текст"
    assert message.answered is None


async def test_safe_edit_answers_user_message() -> None:
    """Сообщения пользователя нельзя редактировать — нужен ответ."""
    message = cast(Message, _FakeMessage(_bad_request("message can't be edited")))

    await _safe_edit(message, "текст")

    assert message.edited is None
    assert message.answered == "текст"


async def test_safe_edit_ignores_not_modified() -> None:
    message = cast(Message, _FakeMessage(_bad_request("message is not modified")))

    await _safe_edit(message, "текст")

    assert message.edited is None
    assert message.answered is None


def _result(user_id: int, place: int, wins: int, yen: int) -> SeasonResult:
    return SeasonResult(
        season_id=1,
        user_id=user_id,
        place=place,
        wins=wins,
        reward=SeasonRewardSummary(yen=yen),
    )


def test_format_season_rewards_includes_own_reward() -> None:
    results = [
        _result(1, 1, 30, 10000),
        _result(2, 1, 30, 7500),
    ]

    text = pvp.format_season_rewards("UMAZING", results, 2, 20)

    assert "UMAZING" in text
    # Своя награда: место, победы и сумма в йенах.
    assert "место 1, 30 побед" in text
    assert "7 500 ¥" in text


def test_format_season_rewards_without_own_result() -> None:
    results = [_result(1, 1, 30, 10000)]

    text = pvp.format_season_rewards("UMAZING", results, 99, 20)

    assert "ты не получил награду за этот сезон" in text


def test_format_season_rewards_empty_table() -> None:
    text = pvp.format_season_rewards("UMAZING", [], 1, 20)

    assert pvp.REWARD_NONE_LINE in text
    assert "ты не получил награду за этот сезон" in text


# ---------------------------------------------------------------------------
# Кнопка «Назад» в пагинации выбора карт и возврат в колоду
# ---------------------------------------------------------------------------


class _FakeInventory:
    """Заглушка InventoryService для регистрации целей пагинации."""


@pytest.fixture(autouse=True)
def _register_targets() -> None:
    from animecards.backend.bot.pagination import register_default_targets

    register_default_targets(_FakeInventory())  # type: ignore[arg-type]


def _keyboard_has_back(kb) -> bool:
    return any(
        "Назад" in (button.text or "") for row in kb.inline_keyboard for button in row
    )


def test_seasonal_pagination_has_back_button() -> None:
    """В пагинации выбора карт для колоды есть кнопка «Назад»."""
    from animecards.backend.bot.keyboards.pagination import inventory_page_kb
    from animecards.backend.bot.pagination import SeasonalCardsTarget

    target = SeasonalCardsTarget(_FakeInventory())  # type: ignore[arg-type]
    kb = inventory_page_kb(target, 0, 3)

    assert target.page_back_button() is not None
    assert _keyboard_has_back(kb)


def test_regular_pagination_has_no_back_button() -> None:
    """Обычная пагинация карт не получает кнопку «Назад» (поведение не изменилось)."""
    from animecards.backend.bot.keyboards.pagination import inventory_page_kb
    from animecards.backend.bot.pagination import UserCardsTarget

    target = UserCardsTarget(_FakeInventory())  # type: ignore[arg-type]
    kb = inventory_page_kb(target, 0, 3)

    assert target.page_back_button() is None
    assert not _keyboard_has_back(kb)


class _FakeDeckService:
    async def get_deck(self, user_id: int) -> list:
        return []


class _FakeMatchmakingService:
    async def is_in_queue(self, user_id: int) -> bool:
        return False


class _FakePhotoMessage:
    """Сообщение-фото: отслеживает answer/delete/edit_text."""

    def __init__(self, photo: bool) -> None:
        self.photo = [object()] if photo else None
        self.answered: str | None = None
        self.deleted = False
        self.edited: str | None = None

    async def answer(self, text: str, parse_mode=None, reply_markup=None) -> None:
        self.answered = text

    async def delete(self) -> None:
        self.deleted = True

    async def edit_text(self, text: str, parse_mode=None, reply_markup=None) -> None:
        self.edited = text


async def test_render_deck_photo_uses_answer_and_delete() -> None:
    """Возврат из пагинации (фото): фото удаляется, колода отправляется новым сообщением."""
    from animecards.backend.bot.handlers.pvp import _render_deck

    message = _FakePhotoMessage(photo=True)
    await _render_deck(
        cast(Message, message),
        1,
        pvp_deck_service=_FakeDeckService(),  # type: ignore[arg-type]
        pvp_matchmaking_service=_FakeMatchmakingService(),  # type: ignore[arg-type]
    )

    assert message.answered is not None
    assert message.deleted is True
    assert message.edited is None


async def test_render_deck_text_uses_edit() -> None:
    """Для текстового сообщения колода редактируется на месте."""
    from animecards.backend.bot.handlers.pvp import _render_deck

    message = _FakePhotoMessage(photo=False)
    await _render_deck(
        cast(Message, message),
        1,
        pvp_deck_service=_FakeDeckService(),  # type: ignore[arg-type]
        pvp_matchmaking_service=_FakeMatchmakingService(),  # type: ignore[arg-type]
    )

    assert message.edited is not None
    assert message.deleted is False
    assert message.answered is None
