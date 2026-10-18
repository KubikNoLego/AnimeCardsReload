from datetime import datetime, timezone

from sqlalchemy import select, update

from ..models import BattleInventory, PvPSearchQueue

from .base import Repository


class PvPSearchQueueRepository(Repository):
    model = PvPSearchQueue

    async def find_by_user(self, user_id: int) -> PvPSearchQueue | None:
        stmt = select(self.model).where(self.model.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def enqueue(self, user_id: int, deck_value: int) -> PvPSearchQueue:
        if deck_value < 0:
            raise ValueError("Сила колоды не может быть отрицательной")

        exists = await self.find_by_user(user_id)

        if exists is not None:
            return exists

        entry = self.model(
            user_id=user_id,
            deck_value=deck_value,
            joined_at=datetime.now(timezone.utc),
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def dequeue(self, user_id: int) -> None:
        entry = await self.find_by_user(user_id)

        if entry is None:
            raise LookupError(
                f"Пользователь с id={user_id} не стоит в очереди PvP"
            )

        await self.session.delete(entry)
        await self.session.flush()

    async def find_opponent(
        self, user_id: int, deck_value: int, spread: int = 100
    ) -> PvPSearchQueue | None:
        stmt = (
            select(self.model)
            .where(
                self.model.user_id != user_id,
                self.model.deck_value.between(
                    deck_value - spread, deck_value + spread
                ),
            )
            .order_by(self.model.joined_at)
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class BattleInventoryRepository(Repository):
    model = BattleInventory

    async def find_by_user(self, user_id: int) -> BattleInventory | None:
        stmt = select(self.model).where(self.model.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create(self, user_id: int) -> BattleInventory:
        inventory = await self.find_by_user(user_id)

        if inventory is not None:
            return inventory

        inventory = self.model(user_id=user_id)
        self.session.add(inventory)
        await self.session.flush()
        return inventory

    async def set_card(
        self, user_id: int, slot: str, card_id: int | None
    ) -> BattleInventory:
        if slot not in {
            "common_id",
            "uncommon_id",
            "mythic_id",
            "legend_id",
            "hrono_id",
        }:
            raise ValueError(f"Неизвестный слот боевой колоды: {slot}")

        await self.get_or_create(user_id)

        stmt = (
            update(self.model)
            .where(self.model.user_id == user_id)
            .values(**{slot: card_id})
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        inventory = result.scalar_one_or_none()

        if inventory is None:
            raise LookupError(
                f"Боевая колода пользователя с id={user_id} не найдена"
            )

        return inventory
