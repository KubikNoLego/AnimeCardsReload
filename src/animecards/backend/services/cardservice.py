import logging

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.services.abstract import Service
from animecards.database.models import Card
from animecards.database.models.types import CardType
from animecards.database.repositories import CardRepository

logger = logging.getLogger(__name__)


class CardService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
    ) -> None:
        super().__init__(sessionmaker)

    async def get_cards(self) -> list[Card]:
        async with self.session() as session:
            return await CardRepository(session).list_all()

    async def get_names(self, card_ids: set[int]) -> dict[int, str]:
        async with self.session() as session:
            return await CardRepository(session).get_names(card_ids)

    async def get_cards_page(self, offset: int = 0, limit: int = 30) -> list[Card]:
        offset = max(offset, 0)
        limit = min(max(limit, 1), 100)
        async with self.session() as session:
            return await CardRepository(session).list_page(offset, limit)

    async def find_by_id(self, card_id: int) -> Card | None:
        """Поиск карты по id."""
        async with self.session() as session:
            return await CardRepository(session).find_by_id(card_id)

    async def find_by_name(self, name: str) -> Card | None:
        """Поиск карты по имени."""
        async with self.session() as session:
            return await CardRepository(session).find_by_name(name)

    async def find_droppable(self) -> list[Card]:
        """Список всех карт, доступных для дропа."""
        async with self.session() as session:
            return await CardRepository(session).find_droppable()

    async def find_by_verse(self, verse_id: int) -> list[Card]:
        """Список карт по вселенной (verse_id)."""
        async with self.session() as session:
            return await CardRepository(session).find_by_verse(verse_id)

    async def find_by_rarity(self, rarity_id: int) -> list[Card]:
        """Список карт по редкости (rarity_id)."""
        async with self.session() as session:
            return await CardRepository(session).find_by_rarity(rarity_id)

    async def search_cards(
        self,
        name: str | None = None,
        verse_id: int | None = None,
        rarity_id: int | None = None,
        offset: int = 0,
        limit: int = 30,
    ) -> list[Card]:
        offset = max(offset, 0)
        limit = min(max(limit, 1), 100)
        if verse_id is not None and verse_id <= 0:
            verse_id = None
        if rarity_id is not None and rarity_id <= 0:
            rarity_id = None
        if name is not None and not name.strip():
            name = None
        async with self.session() as session:
            return await CardRepository(session).search(
                name=name,
                verse_id=verse_id,
                rarity_id=rarity_id,
                offset=offset,
                limit=limit,
            )

    async def create_card(
        self,
        name: str,
        value: int,
        verse_id: int,
        rarity_id: int,
        icon: str,
        shiny_icon: str | None = None,
        droppable: bool = True,
        card_type: CardType = CardType.STANDARD,
    ) -> Card:
        if value < 0:
            raise ValueError("Ценность карты не может быть отрицательной")

        async with self.session() as session:
            card = Card(
                name=name,
                value=value,
                verse_id=verse_id,
                rarity_id=rarity_id,
                icon=icon,
                shiny_icon=shiny_icon,
                droppable=droppable,
                card_type=card_type,
            )
            session.add(card)
            await session.flush()
            logger.info(
                "Создана карта: id=%s name=%r value=%s rarity_id=%s",
                card.id,
                name,
                value,
                rarity_id,
            )
            return card

    async def set_droppable(self, card_id: int, droppable: bool) -> bool:
        async with self.session() as session:
            stmt = (
                update(Card)
                .where(Card.id == card_id)
                .values(droppable=droppable)
                .returning(Card.droppable)
            )
            result = await session.execute(stmt)
            current = result.scalar_one_or_none()

            if current is None:
                logger.warning("Изменение droppable: карта не найдена id=%s", card_id)
                raise LookupError(f"Карта с id={card_id} не найдена")

            logger.info(
                "Обновление droppable карты: id=%s droppable=%s",
                card_id,
                droppable,
            )
            return current
