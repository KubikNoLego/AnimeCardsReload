import logging
from sqlalchemy import update

from ..models import Card
from ..models.enums import CardType

from .base import Repository

logger = logging.getLogger(__name__)

class CardRepository(Repository):
    model = Card

    async def find_by_id(self, card_id: int) -> Card | None:
        logger.debug("Поиск карты по id=%s", card_id)
        cards = await self.filter(self.model.id == card_id)
        return cards[0] if cards else None

    async def find_by_name(self, name: str) -> Card | None:
        cards = await self.filter(self.model.name == name)
        return cards[0] if cards else None

    async def find_droppable(self) -> list[Card]:
        return await self.filter(self.model.droppable == True)  # noqa: E712

    async def find_by_verse(self, verse_id: int) -> list[Card]:
        return await self.filter(self.model.verse_id == verse_id)

    async def find_by_rarity(self, rarity_id: int) -> list[Card]:
        return await self.filter(self.model.rarity_id == rarity_id)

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

        card = self.model(
            name=name,
            value=value,
            verse_id=verse_id,
            rarity_id=rarity_id,
            icon=icon,
            shiny_icon=shiny_icon,
            droppable=droppable,
            card_type=card_type,
        )
        self.session.add(card)
        await self.session.flush()
        logger.info("Создана карта: id=%s name=%r value=%s rarity_id=%s", card.id, name, value, rarity_id)
        return card

    async def set_droppable(self, card_id: int, droppable: bool) -> bool:
        stmt = (
            update(self.model)
            .where(self.model.id == card_id)
            .values(droppable=droppable)
            .returning(self.model.droppable)
        )
        result = await self.session.execute(stmt)
        current = result.scalar_one_or_none()

        if current is None:
            logger.warning("Изменение droppable: карта не найдена id=%s", card_id)
            raise LookupError(f"Карта с id={card_id} не найдена")

        logger.info("Обновление droppable карты: id=%s droppable=%s", card_id, droppable)
        return current
