import logging
from html import escape

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka

from animecards.backend.bot.filters.private import Private
from animecards.backend.bot.services import ReferralNotifier
from animecards.backend.services import ReferralService, UserService
from animecards.backend.settings import Settings as settings

from ..keyboards import main_kb
from ..messages import start

logger = logging.getLogger(__name__)

router = Router()

_REFERRAL_PREFIX = "ref_"


def _extract_referrer_id(text: str | None) -> int | None:
    """Извлекает ID пригласившего из deep link-параметра /start."""
    parts = (text or "").split(maxsplit=1)
    if len(parts) < 2:
        return None

    argument = parts[1]
    if not argument.startswith(_REFERRAL_PREFIX):
        return None

    try:
        return int(argument[len(_REFERRAL_PREFIX) :])
    except ValueError:
        logger.warning("Некорректный реферальный параметр: %r", argument)
        return None


@router.message(Command("start"), Private())
async def _(
    message: Message,
    user_service: FromDishka[UserService],
    referral_service: FromDishka[ReferralService],
):
    telegram_user = message.from_user

    cou = await user_service.create_or_update(
        telegram_user.id, telegram_user.username, escape(telegram_user.first_name)
    )

    referrer_id = _extract_referrer_id(message.text)
    if referrer_id is not None and cou == "created":
        registration = await referral_service.register_referral(
            referral_id=telegram_user.id,
            referrer_id=referrer_id,
        )

        if registration.reward is not None and message.bot is not None:
            await ReferralNotifier(message.bot).send_reward(registration.reward)

    await message.answer(
        start.HELLO.format(channel=settings.info.channel, chat=settings.info.chat),
        reply_markup=main_kb(),
        disable_web_page_preview=True,
    )
