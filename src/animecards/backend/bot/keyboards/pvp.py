from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.data.pagination import PaginationCallback


def deck_kb():
    """Кнопка «Выбрать карты» — открывает пагинацию сезонных карт пользователя."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🎴 Выбрать карты",
        callback_data=PaginationCallback(category="seasonalcards", step=0),
    )
    return builder.as_markup()
