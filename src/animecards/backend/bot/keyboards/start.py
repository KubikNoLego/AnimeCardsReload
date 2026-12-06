from random import randint

from aiogram.utils.keyboard import ReplyKeyboardBuilder


def main_kb():
    """Создать главную клавиатуру ответов.

    Returns:
        ReplyKeyboardMarkup с основными кнопками
    """
    buttons = [
        "🎴 Баннеры",
        "🛒 Магазин",
        "👤 Профиль",
        "🏆 Топ игроков",
        " ⚔️ Арена",
        "🔁 Трейды",
    ]
    builder = ReplyKeyboardBuilder()
    [builder.button(text=item) for item in buttons]
    builder.adjust(3, 3)

    return builder.as_markup(
        resize_keyboard=True,
        input_field_placeholder=(
            "🌟 <- это ты" if randint(1, 1000) == 777 else "Меню 🌟"
        ),
    )
