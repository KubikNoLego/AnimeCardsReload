"""PvP-колода игрока: слоты по редкостям, выбор карт и снимки колоды."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from animecards.backend.exceptions import (
    CardAlreadyInDeckError,
    CardNotOwnedError,
    NotSeasonalCardError,
)
from animecards.database.models.cards import UserCard
from animecards.database.models.pvp import PvPDeck
from animecards.database.models.types import CardType
from animecards.database.repositories.pvp_repository import PvPDeckRepository
from animecards.database.repositories.rarity_repository import RarityRepository
from animecards.schemas.pvp import PvPCardSnapshot, PvPDeckSnapshot

from ..abstract import Service

logger = logging.getLogger(__name__)


async def ensure_deck(session: AsyncSession, user_id: int) -> list[PvPDeck]:
    """Гарантирует наличие слота под каждую редкость и возвращает колоду.

    Слоты фиксированы (по одной на редкость); отсутствующие слоты создаются.
    """
    repository = PvPDeckRepository(session)
    decks = await repository.get_user_deck(user_id)

    rarities = await RarityRepository(session).list_all()
    existing_ids = {deck.rarity_id for deck in decks}

    missing = [rarity.id for rarity in rarities if rarity.id not in existing_ids]
    for rarity_id in missing:
        await repository.create(user_id, rarity_id)
        logger.debug("Создан слот PvP-колоды: user=%s rarity_id=%s", user_id, rarity_id)

    if missing:
        return await repository.get_user_deck(user_id)

    return decks


def build_card_snapshot(deck: PvPDeck) -> PvPCardSnapshot | None:
    """Снимок карты слота; ``None`` для пустого слота."""
    usercard = deck.usercard
    if usercard is None or usercard.card is None:
        return None

    card = usercard.card
    base_value = card.price(usercard.shiny)

    return PvPCardSnapshot(
        user_card_id=usercard.id,
        card_id=card.id,
        card_name=card.name,
        rarity_id=deck.rarity_id,
        rarity_name=deck.rarity.name,
        shiny=usercard.shiny,
        base_value=base_value,
        final_value=base_value,
        ability_id=card.ability.id if card.ability is not None else None,
        ability_name=card.ability.name if card.ability is not None else None,
    )


def build_deck_snapshot(decks: list[PvPDeck]) -> PvPDeckSnapshot:
    """Снимок колоды: только заполненные слоты (пустые слоты стоят 0)."""
    cards = [
        snapshot
        for snapshot in (build_card_snapshot(deck) for deck in decks)
        if snapshot is not None
    ]
    return PvPDeckSnapshot(cards=cards)


class PvPDeckService(Service):
    async def get_deck(self, user_id: int) -> list[PvPDeck]:
        async with self.session() as session:
            return await ensure_deck(session, user_id)

    async def get_or_create_deck(self, user_id: int) -> list[PvPDeck]:
        """Совместимость со старым именем: колода гарантированно существует."""
        return await self.get_deck(user_id)

    async def set_card(self, user_id: int, usercard_id: int) -> PvPDeck:
        """Ставит карту пользователя в слот её редкости (заменяя прежнюю).

        Проверяет, что карта принадлежит игроку, имеет тип Seasonal и
        не стоит одновременно в другом слоте колоды.
        """
        async with self.session() as session:
            usercard = await session.scalar(
                select(UserCard)
                .where(UserCard.id == usercard_id, UserCard.user_id == user_id)
                .options(selectinload(UserCard.card))
            )
            if usercard is None:
                raise CardNotOwnedError(usercard_id)

            card = usercard.card
            if card.card_type != CardType.SEASONAL:
                raise NotSeasonalCardError(card.name)

            decks = await ensure_deck(session, user_id)

            occupied = await PvPDeckRepository(session).get_by_user_card(usercard_id)
            if occupied is not None and occupied.user_id == user_id:
                raise CardAlreadyInDeckError(card.name)

            slot = next(deck for deck in decks if deck.rarity_id == card.rarity_id)
            slot.usercard_id = usercard_id

            logger.info(
                "PvP-колода: user=%s rarity_id=%s usercard_id=%s",
                user_id,
                card.rarity_id,
                usercard_id,
            )
            return slot

    async def clear_slot(self, user_id: int, rarity_id: int) -> None:
        """Освобождает слот колоды по редкости."""
        async with self.session() as session:
            repository = PvPDeckRepository(session)
            slot = await repository.get_by_user_and_rarity(user_id, rarity_id)
            if slot is None or slot.usercard_id is None:
                return

            slot.usercard_id = None
            await session.flush()
            logger.info(
                "PvP-колода: слот очищен user=%s rarity_id=%s", user_id, rarity_id
            )

    async def deck_value(self, user_id: int) -> int:
        """Стоимость колоды в йенах: сумма исходных стоимостей карт."""
        decks = await self.get_deck(user_id)
        return build_deck_snapshot(decks).value

    async def build_snapshot(self, user_id: int) -> PvPDeckSnapshot:
        decks = await self.get_deck(user_id)
        return build_deck_snapshot(decks)
