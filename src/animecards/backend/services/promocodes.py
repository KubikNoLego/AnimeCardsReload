from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.exceptions import (
    PromocodeAlreadyUsed,
    PromocodeNotFound,
    PromocodeUseError,
)
from animecards.database.models import Item, Promo, PromoUser, User, UserCard, UserItem
from animecards.database.repositories import PromoRepository
from animecards.schemas.promo import CardReward, ItemReward, PromoReward, YenReward

from .abstract import Service


class PromoService(Service):
    async def find_by_id(self, promo_id: int) -> Promo | None:
        async with self.session() as session:
            return await PromoRepository(session).find_by_id(promo_id)

    async def find_by_user_id(self, user_id: int) -> list[PromoUser] | None:
        async with self.session() as session:
            return await PromoRepository(session).find_user_promos(user_id)

    async def find_by_code(self, code: str) -> Promo | None:
        async with self.session() as session:
            return await PromoRepository(session).find_by_code(code)

    async def find_user_promo(self, user_id: int, code: str) -> PromoUser | None:
        async with self.session() as session:
            return await PromoRepository(session).find_user_promo(
                user_id=user_id, code=code
            )

    async def use_promo(self, user_id: int, code: str) -> PromoReward:
        async with self.session() as session:
            promo = await self.find_by_code(code)
            if not promo:
                raise PromocodeNotFound(code)

            is_used = await self.find_user_promo(user_id=user_id, code=code)
            if is_used:
                raise PromocodeAlreadyUsed()

            try:
                await PromoRepository(session).use_promo(promo.id, user_id)
            except ValueError as _ex:
                raise PromocodeUseError(str(_ex))

            await self.apply_rewards(session, user_id, promo.reward)
            return promo.reward

    async def apply_rewards(
        self,
        session: AsyncSession,
        user_id: int,
        reward: PromoReward,
    ) -> None:
        balance = 0
        cards: dict[int, int] = defaultdict(int)
        items: dict[str, int] = defaultdict(int)

        for entry in reward.rewards:
            match entry:
                case YenReward():
                    balance += entry.amount

                case CardReward():
                    cards[entry.card_id] += 1

                case ItemReward():
                    items[entry.code] += entry.amount

        if balance:
            stmt = (
                update(User)
                .where(User.id == user_id)
                .values(balance=User.balance + balance)
            )
            await session.execute(stmt)

        if cards:
            now = datetime.now(UTC)

            values = [
                {
                    "user_id": user_id,
                    "card_id": card_id,
                    "quantity": quantity,
                    "shiny": False,
                    "obtained_at": now,
                }
                for card_id, quantity in cards.items()
            ]

            stmt = insert(UserCard).values(values)

            stmt = stmt.on_conflict_do_update(
                index_elements=["user_id", "card_id"],
                set_={
                    "quantity": UserCard.quantity + stmt.excluded.quantity,
                },
            )

            await session.execute(stmt)

        # 4. Выдаём предметы.
        if items:
            result = await session.execute(
                select(Item.id, Item.code).where(Item.code.in_(items))
            )

            item_ids = {code: item_id for item_id, code in result}

            missing = items.keys() - item_ids.keys()
            if missing:
                raise LookupError(f"Предметы не найдены: {', '.join(missing)}")

            values = [
                {
                    "user_id": user_id,
                    "item_id": item_ids[code],
                    "amount": amount,
                }
                for code, amount in items.items()
            ]

            stmt = insert(UserItem).values(values)

            stmt = stmt.on_conflict_do_update(
                index_elements=["user_id", "item_id"],
                set_={
                    "amount": UserItem.amount + stmt.excluded.amount,
                },
            )

            await session.execute(stmt)
