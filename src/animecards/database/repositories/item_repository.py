import logging

from sqlalchemy import select, update

from ..models import Item, UserItem
from .base import Repository

logger = logging.getLogger(__name__)


class ItemRepository(Repository):
    model = Item

    async def find_by_code(self, code: str) -> Item | None:
        stmt = select(self.model).where(self.model.code == code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_names(self, codes: set[str]) -> dict[str, str]:
        if not codes:
            return {}

        stmt = select(self.model.code, self.model.name).where(
            self.model.code.in_(codes)
        )
        result = await self.session.execute(stmt)
        return dict(result.all())


class UserItemRepository(Repository):
    model = UserItem

    async def find_item(self, user_id: int, item_id: int) -> UserItem | None:
        stmt = select(self.model).where(
            self.model.user_id == user_id,
            self.model.item_id == item_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_item_by_code(self, user_id: int, code: str) -> UserItem | None:
        stmt = (
            select(self.model)
            .join(Item, Item.id == self.model.item_id)
            .where(
                self.model.user_id == user_id,
                Item.code == code,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_by_user(self, user_id: int) -> list[UserItem]:
        return await self.filter(self.model.user_id == user_id)

    async def add_amount(self, user_id: int, item_id: int, amount: int) -> UserItem:
        if amount < 0:
            raise ValueError("Количество не может быть отрицательным")

        entry = await self.find_item(user_id, item_id)

        if entry is None:
            entry = self.model(user_id=user_id, item_id=item_id, amount=amount)
            self.session.add(entry)
            await self.session.flush()
            logger.debug(
                "Добавлен предмет в инвентарь: user=%s item=%s amount=%s",
                user_id,
                item_id,
                amount,
            )
            return entry

        stmt = (
            update(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.item_id == item_id,
            )
            .values(amount=self.model.amount + amount)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        updated = result.scalar_one_or_none()

        if updated is None:
            logger.warning(
                "Добавление предмета: предмет не найден у пользователя id=%s item=%s",
                user_id,
                item_id,
            )
            raise LookupError(
                f"Предмет с id={item_id} не найден у пользователя с id={user_id}"
            )

        logger.debug(
            "Увеличено количество предмета в инвентаре: user=%s item=%s amount=%s new=%s",
            user_id,
            item_id,
            amount,
            updated.amount,
        )
        return updated

    async def remove_amount(self, user_id: int, item_id: int, amount: int) -> UserItem:
        if amount < 0:
            raise ValueError("Количество не может быть отрицательным")

        entry = await self.find_item(user_id, item_id)

        if entry is None:
            logger.warning(
                "Списание предмета: предмет не найден id=%s item=%s", user_id, item_id
            )
            raise LookupError(
                f"Предмет с id={item_id} не найден у пользователя с id={user_id}"
            )

        if entry.amount < amount:
            logger.warning(
                "Списание предмета: недостаточно id=%s item=%s есть=%s нужно=%s",
                user_id,
                item_id,
                entry.amount,
                amount,
            )
            raise ValueError(
                f"Недостаточно предмета id={item_id} "
                f"у пользователя id={user_id} "
                f"(есть {entry.amount}, нужно {amount})"
            )

        stmt = (
            update(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.item_id == item_id,
            )
            .values(amount=self.model.amount - amount)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        updated = result.scalar_one_or_none()

        if updated is None:
            logger.warning(
                "Списание предмета: запись не найдена id=%s item=%s", user_id, item_id
            )
            raise LookupError(
                f"Предмет с id={item_id} не найден у пользователя с id={user_id}"
            )

        logger.debug(
            "Уменьшено количество предмета в инвентаре: user=%s item=%s amount=%s new=%s",
            user_id,
            item_id,
            amount,
            updated.amount,
        )
        return updated

    async def set_active(self, user_id: int, item_id: int, active: bool) -> UserItem:
        stmt = (
            update(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.item_id == item_id,
            )
            .values(active=active)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        updated = result.scalar_one_or_none()

        if updated is None:
            logger.warning(
                "Активация предмета: предмет не найден у пользователя id=%s item=%s",
                user_id,
                item_id,
            )
            raise LookupError(
                f"Предмет с id={item_id} не найден у пользователя с id={user_id}"
            )

        logger.debug(
            "Изменен активный статус предмета: user=%s item=%s active=%s",
            user_id,
            item_id,
            active,
        )
        return updated
