from aiogram.utils.keyboard import InlineKeyboardBuilder


def profile_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="💪 Баффы", callback_data="buffs")
    builder.button(text="🔗 Рефералы", callback_data="referrals")
    builder.button(text="🎒 Инвентарь", callback_data="inventory")

    builder.adjust(1)

    return builder.as_markup()
