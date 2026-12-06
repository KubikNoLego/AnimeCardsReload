from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder


def back(*callbacks: CallbackData | str):
    builder = InlineKeyboardBuilder()
    [builder.button(text="🔙 Назад", callback_data=callback) for callback in callbacks]

    return builder.as_markup()
