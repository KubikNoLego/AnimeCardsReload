from sqlalchemy import select

from ..models import Rarity

from .base import Repository


class RarityRepository(Repository):
    model = Rarity

    async def find_by_id(self, rarity_id: int) -> Rarity | None:
        rarities = await self.filter(self.model.id == rarity_id)
        return rarities[0] if rarities else None

    async def find_by_name(self, name: str) -> Rarity | None:
        rarities = await self.filter(self.model.name == name)
        return rarities[0] if rarities else None

    async def list_all(self) -> list[Rarity]:
        stmt = select(self.model).order_by(self.model.id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_rarity(
        self,
        name: str,
        drop_rate: int = 100,
        luck_multiplier: float = 1.0,
        value: int = 0,
    ) -> Rarity:
        if drop_rate < 0:
            raise ValueError("Шанс дропа не может быть отрицательным")

        if value < 0:
            raise ValueError("Ценность редкости не может быть отрицательной")

        rarity = self.model(
            name=name,
            drop_rate=drop_rate,
            luck_multiplier=luck_multiplier,
            value=value,
        )
        self.session.add(rarity)
        await self.session.flush()
        return rarity
