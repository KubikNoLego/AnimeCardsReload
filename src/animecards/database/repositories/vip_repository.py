from datetime import datetime

from sqlalchemy import select, update

from ..models import VipSubscription

from .base import Repository


class VipRepository(Repository):
    model = VipSubscription

    async def find_by_user(self, user_id: int) -> VipSubscription | None:
        stmt = select(self.model).where(self.model.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def grant_vip(
        self, user_id: int, start_date: datetime, end_date: datetime
    ) -> VipSubscription:
        if end_date <= start_date:
            raise ValueError("Дата окончания VIP раньше даты начала")

        exists = await self.find_by_user(user_id)

        if exists is not None:
            stmt = (
                update(self.model)
                .where(self.model.user_id == user_id)
                .values(start_date=start_date, end_date=end_date)
                .returning(self.model)
            )
            result = await self.session.execute(stmt)
            updated = result.scalar_one_or_none()

            if updated is None:
                raise LookupError(
                    f"VIP-подписка пользователя с id={user_id} не найдена"
                )

            return updated

        vip = self.model(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
        )
        self.session.add(vip)
        await self.session.flush()
        return vip

    async def revoke_vip(self, user_id: int) -> None:
        vip = await self.find_by_user(user_id)

        if vip is None:
            raise LookupError(
                f"VIP-подписка пользователя с id={user_id} не найдена"
            )

        await self.session.delete(vip)
        await self.session.flush()
