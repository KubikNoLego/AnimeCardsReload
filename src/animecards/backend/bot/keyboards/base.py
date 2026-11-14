from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from aiogram.filters.callback_data import CallbackData


def back(*callbacks: CallbackData | str):
    builder = InlineKeyboardBuilder()
    [builder.button(text="🔙 Назад", callback_data=callback) for callback in callbacks]
    
    return builder.as_markup()