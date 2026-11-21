from aiogram import Router, F
from aiogram.types import CallbackQuery
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.services.gachaservice import GachaService
from animecards.database.models import User
from animecards.database.repositories import (
    ProfileRepository,
    UserRepository,
)
from animecards.backend.bot.keyboards.titles import (
    spin_again_keyboard,
    title_shop_keyboard,
    titles_list_keyboard,
)
from animecards.backend.bot.keyboards.data.titles import TitlePage, TitleSelect
from animecards.backend.bot.settings import Settings

router = Router()


def format_title_buffs(buffs: dict) -> str:
    lines: list[str] = []
    if buffs.get("time_skip"):
        lines.append(f"⏳ Ускорение открытия: −{buffs['time_skip']} мин.")
    if buffs.get("yen_boost"):
        lines.append(f"💰 Бонус к йенам: +{int(buffs['yen_boost'] * 100)}%")
    if buffs.get("luck_boost"):
        lines.append(f"🍀 Бонус к удаче: +{int(buffs['luck_boost'] * 100)}%")
    if buffs.get("shiny_boost"):
        lines.append(f"✨ Бонус к шайни: +{int(buffs['shiny_boost'] * 100)}%")
    return "\n".join(lines) if lines else "Нет активных бонусов"

@router.callback_query(F.data == "title_shop")
async def _(callback: CallbackQuery):
    ...