import logging
from html import escape

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from animecards.backend.bot.filters.private import Private
from animecards.backend.bot.settings import Settings as settings
from animecards.backend.services import UserService

from ..keyboards import main_kb
from ..messages import start

logger = logging.getLogger(__name__)


router = Router()


@router.message(Command("start"), Private())
async def _(message: Message, user_service: UserService):
    telegram_user = message.from_user

    await user_service.create_or_update(
        telegram_user.id, telegram_user.username, escape(telegram_user.first_name)
    )

    logger.info(
        "Регистрация/обновление пользователя через /start: user=%s username=%r",
        telegram_user.id,
        telegram_user.username,
    )

    await message.answer(
        start.HELLO.format(channel=settings.info.channel, chat=settings.info.chat),
        reply_markup=main_kb(),
        disable_web_page_preview=True,
    )
