from datetime import datetime, timezone

from sqlalchemy import update

from ..models import Trade

from .base import Repository


class TradeRepository(Repository):
    model = Trade

    async def find_by_id(self, trade_id: int) -> Trade | None:
        trades = await self.filter(self.model.id == trade_id)
        return trades[0] if trades else None

    async def find_by_user(self, user_id: int) -> list[Trade]:
        return await self.filter(self.model.user_id == user_id)

    async def create_trade(self, user_id: int, card_id: int) -> Trade:
        trade = self.model(user_id=user_id, card_id=card_id)
        self.session.add(trade)
        await self.session.flush()
        return trade

    async def set_partner(
        self, trade_id: int, partner_id: int, partner_card: int
    ) -> Trade:
        stmt = (
            update(self.model)
            .where(self.model.id == trade_id)
            .values(
                partner_id=partner_id,
                partner_card=partner_card,
                partner_added_at=datetime.now(timezone.utc),
            )
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        trade = result.scalar_one_or_none()

        if trade is None:
            raise LookupError(f"Обмен с id={trade_id} не найден")

        return trade

    async def remove_trade(self, trade_id: int) -> None:
        trade = await self.find_by_id(trade_id)

        if trade is None:
            raise LookupError(f"Обмен с id={trade_id} не найден")

        await self.session.delete(trade)
        await self.session.flush()
