from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..models import Card
from .base import Repository


class CardRepository(Repository):
    model = Card

    async def find_by_id(self, card_id: int) -> Card | None:
        cards = await self.filter(self.model.id == card_id)
        return cards[0] if cards else None

    async def find_by_name(self, name: str) -> Card | None:
        cards = await self.filter(self.model.name == name)
        return cards[0] if cards else None

    async def find_droppable(self) -> list[Card]:
        return await self.filter(self.model.droppable == True)

    async def find_by_verse(self, verse_id: int) -> list[Card]:
        return await self.filter(self.model.verse_id == verse_id)

    async def find_by_rarity(self, rarity_id: int) -> list[Card]:
        return await self.filter(self.model.rarity_id == rarity_id)

    async def get_names(self, card_ids: set[int]) -> dict[int, str]:
        if not card_ids:
            return {}
        stmt = select(self.model.id, self.model.name).where(self.model.id.in_(card_ids))
        result = await self.session.execute(stmt)
        return dict(result.all())

    async def search(
        self,
        name: str | None = None,
        verse_id: int | None = None,
        rarity_id: int | None = None,
        offset: int = 0,
        limit: int = 30,
    ) -> list[Card]:
        """Универсальный поиск карт по имени/вселенной/редкости с пагинацией."""
        stmt = (
            select(self.model)
            .options(
                selectinload(self.model.verse),
                selectinload(self.model.rarity),
            )
            .order_by(self.model.id)
            .offset(max(offset, 0))
            .limit(min(max(limit, 1), 100))
        )
        conditions = []
        if name:
            q = name.strip()
            if q:
                conditions.append(self.model.name.ilike(f"%{q}%"))
        if verse_id is not None:
            conditions.append(self.model.verse_id == verse_id)
        if rarity_id is not None:
            conditions.append(self.model.rarity_id == rarity_id)
        if conditions:
            stmt = stmt.where(*conditions)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_all(self) -> list[Card]:
        stmt = (
            select(self.model)
            .options(
                selectinload(self.model.verse),
                selectinload(self.model.rarity),
            )
            .order_by(self.model.id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_page(self, offset: int = 0, limit: int = 30) -> list[Card]:
        stmt = (
            select(self.model)
            .options(
                selectinload(self.model.verse),
                selectinload(self.model.rarity),
            )
            .order_by(self.model.id)
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
