import logging
from collections.abc import Sequence

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from animecards.backend.bot.keyboards.data.pagination import (
    SeasonalCardSelectCallback,
)
from animecards.backend.bot.keyboards.pvp import deck_kb
from animecards.backend.services.pvpservice import PvPDeckService
from animecards.database.models.pvp import PvPDeck

logger = logging.getLogger(__name__)

router = Router()

RARITY_ICONS = {1: "🥉", 2: "🥈", 3: "🥇", 4: "💎", 5: "👑"}


def format_deck(decks: Sequence[PvPDeck]) -> str:
    """Форматирует колоду игрока как список слотов по редкостям."""
    lines = ["⚔️ <b>Арена</b>", "", "<b>Боевая колода:</b>", ""]

    for deck in sorted(decks, key=lambda deck: deck.rarity_id):
        icon = RARITY_ICONS.get(deck.rarity_id, "🎴")

        if deck.usercard is not None and deck.usercard.card is not None:
            card = deck.usercard.card
            shiny = " ✨" if deck.usercard.shiny else ""
            slot = (
                f"<b>{card.name}</b>{shiny} × {deck.usercard.quantity}"
                f"\n│ <i>{card.verse.pretty_name}</i>"
            )
        else:
            slot = "<i>— пусто —</i>"

        lines.append(f"{icon} <b>{deck.rarity.name}</b>: {slot}")

    filled = sum(1 for deck in decks if deck.usercard is not None)
    lines.extend(("", f"Заполнено: <b>{filled}/{len(decks)}</b> слотов"))

    return "\n".join(lines)


@router.message(F.text == "⚔️ Арена")
async def _(message: Message, pvp_deck_service: PvPDeckService):
    decks = await pvp_deck_service.get_or_create_deck(message.from_user.id)

    await message.answer(
        format_deck(decks),
        parse_mode="HTML",
        reply_markup=deck_kb(),
    )


@router.callback_query(SeasonalCardSelectCallback.filter())
async def _(callback: CallbackQuery, callback_data: SeasonalCardSelectCallback):
    # TODO: логика выбора карты — пишется вручную.
    # Кнопка «🎴 Выбрать карту» стоит над пагинацией на каждой странице
    # сезонных карт; callback_data.page — номер отображаемой страницы
    # (по одной карте на страницу). Текущие фильтры и сортировка лежат
    # в FSM под ключом "seasonalcards" (см. SeasonalCardsTarget).
    await callback.answer()
