from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.pagination import PaginationCallback
from animecards.backend.bot.settings import Settings


def title_shop_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура магазина титулов."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"🎴 Открыть титул",
        callback_data="open_title",
    )
    builder.button(
        text="📖 Мои титулы",
        callback_data=PaginationCallback(category="titles", step=0).pack(),
    )
    builder.attach(InlineKeyboardBuilder.from_markup(back("shop_menu")))
    builder.adjust(1)
    return builder.as_markup()

def spin_again_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура после открытия титула."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🔁 Открыть ещё раз", callback_data="open_title")
    builder.attach(InlineKeyboardBuilder.from_markup(back("title_shop")))
    builder.adjust(1)
    return builder.as_markup()
