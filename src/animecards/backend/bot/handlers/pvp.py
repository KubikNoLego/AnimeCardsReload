import logging

from aiogram import F, Router
from aiogram.types import Message

from animecards.backend.services.pvpservice import PvPDeckService

logger = logging.getLogger(__name__)

router = Router()


@router.message(F.text == "⚔️ Арена")
async def _(message: Message, pvp_deck_service: PvPDeckService):
    decks = await pvp_deck_service.get_or_create_deck(message.from_user.id)
    await message.answer(
        "\n".join(
            [
                f"{deck.rarity.name} => {deck.usercard.card.name if deck.usercard else '<i>Пусто</i>'}"
                for deck in decks
            ]
        )
    )
