from aiogram.utils.keyboard import InlineKeyboardBuilder

def profile_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔗 Рефералы", callback_data="referrals")

    return builder.as_markup()