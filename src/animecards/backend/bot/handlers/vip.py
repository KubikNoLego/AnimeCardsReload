import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from animecards.backend.bot.messages.vip import MAIN
from animecards.backend.bot.settings import Settings as settings
from animecards.backend.bot.filters.private import Private
from animecards.backend.services import UserService

from ..keyboards import main_kb
from ..messages import start

logger = logging.getLogger(__name__)


router = Router()

@router.callback_query(F.data == "vip_shop")
async def _(callback: CallbackQuery):

    await callback.message.answer(
        MAIN.format(
            yen_bonus_percent = int(settings.vip.yen_bonus_percent*100),
            luck_bonus = int(settings.vip.luck_bonus*100),
            seasonal_banner_discount = int(settings.vip.seasonal_banner_discount*100),
            standard_banner_time_reduction = settings.vip.standard_banner_time_reduction
        )
    )