from collections.abc import Sequence

from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.pagination import PaginationCallback
from animecards.backend.bot.keyboards.data.pvp import PvpCallback
from animecards.database.models.pvp import PvPDeck


def arena_kb(in_queue: bool):
    """Главное меню арены."""
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🎴 Моя колода",
        callback_data=PvpCallback(action="deck"),
    )

    if in_queue:
        builder.button(
            text="❌ Отменить поиск",
            callback_data=PvpCallback(action="cancel"),
        )
    else:
        builder.button(
            text="🔍 Найти соперника",
            callback_data=PvpCallback(action="search"),
        )

    builder.button(
        text="🏆 Рейтинг сезона",
        callback_data=PvpCallback(action="leaderboard"),
    )
    builder.button(
        text="🎁 Награды сезона",
        callback_data=PvpCallback(action="rewards"),
    )

    builder.adjust(1)

    return builder.as_markup()


def deck_kb(decks: Sequence[PvPDeck], in_queue: bool):
    """Клавиатура просмотра колоды: очистка слотов, выбор карты, поиск."""
    builder = InlineKeyboardBuilder()

    for deck in sorted(decks, key=lambda deck: deck.rarity_id):
        if deck.usercard is not None:
            builder.button(
                text=f"❌ {deck.rarity.name}",
                callback_data=PvpCallback(action="clear", rarity_id=deck.rarity_id),
            )

    builder.button(
        text="🎴 Выбрать карту",
        callback_data=PaginationCallback(category="seasonalcards", step=0),
    )

    if in_queue:
        builder.button(
            text="❌ Отменить поиск",
            callback_data=PvpCallback(action="cancel"),
        )
    else:
        builder.button(
            text="🔍 Найти соперника",
            callback_data=PvpCallback(action="search"),
        )

    builder.attach(InlineKeyboardBuilder.from_markup(back(PvpCallback(action="menu"))))

    builder.adjust(1)

    return builder.as_markup()


def queue_kb():
    """Клавиатура сообщения «идёт поиск соперника»."""
    builder = InlineKeyboardBuilder()

    builder.button(
        text="❌ Отменить поиск",
        callback_data=PvpCallback(action="cancel"),
    )

    builder.attach(InlineKeyboardBuilder.from_markup(back(PvpCallback(action="menu"))))

    builder.adjust(1)

    return builder.as_markup()
