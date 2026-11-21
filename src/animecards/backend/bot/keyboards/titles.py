from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.titles import TitlePage, TitleSelect
from animecards.backend.bot.settings import Settings


def title_shop_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура магазина титулов."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"🎴 Открыть титул ({Settings.gacha.open_cost} ¥)",
        callback_data="open_title",
    )
    builder.button(
        text="📖 Мои титулы",
        callback_data=TitlePage(page=0).pack(),
    )
    builder.button(text="🔙 Назад", callback_data="shop_menu")
    builder.adjust(1)
    return builder.as_markup()


def spin_again_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура после открытия титула."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🔁 Открыть ещё раз", callback_data="open_title")
    builder.button(text="🔙 Назад", callback_data="title_shop")
    builder.adjust(1)
    return builder.as_markup()


def titles_list_keyboard(page: int, total: int, has_next: bool) -> InlineKeyboardMarkup:
    """Клавиатура пагинации списка титулов."""
    builder = InlineKeyboardBuilder()

    nav = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=TitlePage(page=page - 1).pack(),
            )
        )
    nav.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{total}",
            callback_data="ignore",
        )
    )
    if has_next:
        nav.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=TitlePage(page=page + 1).pack(),
            )
        )
    if nav:
        builder.row(*nav)

    builder.attach(InlineKeyboardBuilder.from_markup(back("title_shop")))
    builder.adjust(1)
    return builder.as_markup()


def title_select_keyboard(title_id: int) -> InlineKeyboardMarkup:
    """Клавиатура выбора титула."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ Выбрать титул",
        callback_data=TitleSelect(title_id=title_id).pack(),
    )
    builder.button(text="🔙 Назад", callback_data=TitlePage(page=0).pack())
    builder.adjust(1)
    return builder.as_markup()
