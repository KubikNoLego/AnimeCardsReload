
import calendar
import logging
from datetime import datetime, timezone

from animecards.database.models import VipSubscription
from animecards.database.repositories import VipRepository

from .abstract import Service


logger = logging.getLogger(__name__)


class VipService(Service):

    async def get_vip(self, user_id: int) -> VipSubscription | None:
        logger.debug("Получение VIP-подписки: user=%s", user_id)

        async with self.session() as session:
            return await VipRepository(session).find_by_user(user_id)

    async def has_vip(self, user_id: int) -> bool:
        vip = await self.get_vip(user_id)

        if vip is None:
            return False

        return vip.end_date > datetime.now(timezone.utc)

    async def grant_vip(
        self,
        user_id: int,
        months: int,
    ) -> VipSubscription:
        if months <= 0:
            raise ValueError("Количество месяцев должно быть положительным")

        now = datetime.now(timezone.utc)

        logger.info(
            "Выдача VIP: user=%s months=%s",
            user_id,
            months,
        )

        async with self.session() as session:
            repo = VipRepository(session)
            current = await repo.find_by_user(user_id)

            if current is not None and current.end_date > now:
                start_date = current.start_date
                end_date = self._add_months(current.end_date, months)
            else:
                start_date = now
                end_date = self._add_months(now, months)

            vip = await repo.grant_vip(
                user_id=user_id,
                start_date=start_date,
                end_date=end_date,
            )

            logger.info(
                "VIP выдан: user=%s start=%s end=%s",
                user_id,
                start_date,
                end_date,
            )

            return vip

    async def revoke_vip(self, user_id: int) -> None:
        logger.info("Отзыв VIP: user=%s", user_id)

        async with self.session() as session:
            await VipRepository(session).revoke_vip(user_id)

        logger.info("VIP отозван: user=%s", user_id)

    @staticmethod
    def _add_months(date: datetime, months: int) -> datetime:
        month = date.month - 1 + months
        year = date.year + month // 12
        month = month % 12 + 1

        day = min(
            date.day,
            calendar.monthrange(year, month)[1],
        )

        return date.replace(
            year=year,
            month=month,
            day=day,
        )
