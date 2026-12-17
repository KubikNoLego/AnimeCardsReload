from typing import Literal

from aiogram.filters.callback_data import CallbackData


class PvpCallback(CallbackData, prefix="pvp"):
    """Коллбэки раздела «⚔️ Арена».

    ``clear`` использует ``rarity_id`` — редкость освобождаемого слота.
    ``deck`` также используется кнопкой «Назад» из пагинации выбора карт.
    """

    action: Literal[
        "menu",
        "deck",
        "search",
        "cancel",
        "leaderboard",
        "rewards",
        "clear",
    ]
    rarity_id: int | None = None
