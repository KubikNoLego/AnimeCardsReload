import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from animecards.backend.expections import UserNotFound, InsufficientFundsError
from animecards.backend.services.abstract import Service
from animecards.database.models import Item, User
from animecards.database.repositories import (
    DailyShopRepository,
    ItemRepository,
    UserItemRepository,
)

logger = logging.getLogger(__name__)


class ShopService(Service):

    async def get_daily_items(
        self, user_id: int
    ) -> list[tuple[Item, bool]]:
        from animecards.backend.bot.utils import settings
        shop_date = datetime.now(timezone.utc).date()
        async with self.session() as session:
            items = await ItemRepository(session).filter(
                Item.id.in_(settings.shop.items)
            )
            items.sort(key=lambda item: item.id)
            purchases = await DailyShopRepository(session).find_by_user_date(
                user_id, shop_date
            )
            purchased_item_ids = {purchase.item_id for purchase in purchases}

            return [
                (item, item.id in purchased_item_ids)
                for item in items
            ]

    @staticmethod
    def get_time_until_next_update() -> str:
        now = datetime.now(timezone.utc)
        midnight = now.replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        ) + timedelta(days=1)
        remaining = int((midnight - now).total_seconds())
        hours, remainder = divmod(remaining, 3600)
        minutes = remainder // 60
        return f"{hours} часов {minutes} минут"

    @classmethod
    def time_until_update(cls) -> str:
        return cls.get_time_until_next_update()

    async def add_item(
        self, code: str, user_id: int, price: int | None = None
    ) -> str:
        if price is not None and price < 0:
            raise ValueError("Цена не может быть отрицательной")

        shop_date = datetime.now(timezone.utc).date()
        async with self.session() as session:
            user = await session.scalar(
                select(User.balance).where(User.id == user_id)
            )
            if user is None:
                logger.warning(
                    "Покупка невозможна: пользователь не найден user=%s",
                    user_id,
                )
                raise UserNotFound(user_id)

            item = await ItemRepository(session).find_by_code(code)
            if item is None:
                logger.warning(
                    "Покупка невозможна: неизвестный предмет code=%r user=%s",
                    code,
                    user_id,
                )
                raise ValueError("Такого предмета нет в магазине")
            if item.price is None or item.price < 0:
                raise ValueError("Этот предмет сейчас не продаётся")
            if price is not None and price != item.price:
                raise ValueError("Цена предмета изменилась, откройте магазин заново")

            price = item.price
            item_name = item.name

            purchases = DailyShopRepository(session)
            updated_user_id = await session.scalar(
                update(User)
                .where(User.id == user_id, User.balance >= price)
                .values(balance=User.balance - price)
                .returning(User.id)
            )
            if updated_user_id is None:
                logger.info(
                    "Недостаточно йен для покупки: user=%s item=%s price=%s",
                    user_id,
                    code,
                    price,
                )
                raise InsufficientFundsError(
                    required=price,
                    available=user
                )

            await UserItemRepository(session).add_amount(user_id, item.id, 1)
            try:
                await purchases.add_purchase(user_id, item.id, shop_date)
            except ValueError as exc:
                raise ValueError(
                    "Этот предмет уже был куплен вами сегодня"
                ) from exc

        logger.info(
            "Покупка в магазине: user=%s item=%s price=%s",
            user_id,
            code,
            price,
        )
        return f"Покупка успешна: {item_name}"
