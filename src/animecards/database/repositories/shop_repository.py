import logging
from datetime import date

from sqlalchemy import select

from ..models import DailyShopPurchase
from .base import Repository

logger = logging.getLogger(__name__)


class DailyShopRepository(Repository):
    model = DailyShopPurchase

    async def find_by_user_date(
        self, user_id: int, shop_date: date
    ) -> list[DailyShopPurchase]:
        return await self.filter(
            self.model.user_id == user_id,
            self.model.shop_date == shop_date,
        )

    async def has_purchase(self, user_id: int, item_id: int, shop_date: date) -> bool:
        logger.debug(
            "Проверка купли: user=%s item=%s date=%s", user_id, item_id, shop_date
        )
        stmt = select(self.model.id).where(
            self.model.user_id == user_id,
            self.model.item_id == item_id,
            self.model.shop_date == shop_date,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def add_purchase(
        self, user_id: int, item_id: int, shop_date: date
    ) -> DailyShopPurchase:
        if await self.has_purchase(user_id, item_id, shop_date):
            raise ValueError(
                f"Предмет с id={item_id} уже куплен "
                f"пользователем с id={user_id} в дату {shop_date}"
            )

        entry = self.model(
            user_id=user_id,
            item_id=item_id,
            shop_date=shop_date,
        )
        self.session.add(entry)
        await self.session.flush()
        logger.info(
            "Произведена покупка в магазине: user=%s item=%s date=%s",
            user_id,
            item_id,
            shop_date,
        )
        return entry
