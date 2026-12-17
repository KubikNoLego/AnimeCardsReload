import logging

from animecards.backend.exceptions import ItemNotFoundError
from animecards.backend.services.abstract import Service
from animecards.database.repositories import ItemRepository, UserItemRepository

logger = logging.getLogger(__name__)


class ItemService(Service):
    async def get_amount(self, code: str, user_id: int) -> int:
        async with self.session() as session:
            user_item = await UserItemRepository(session).get_user_item_by_code(
                user_id, code
            )
            return user_item.amount if user_item is not None else 0

    async def get_names(self, codes: set[str]) -> dict[str, str]:
        async with self.session() as session:
            return await ItemRepository(session).get_names(codes)

    async def has_item(
        self,
        code: str,
        user_id: int,
        amount: int = 1,
    ) -> bool:
        if amount < 0:
            raise ValueError("Количество должно быть >= 0")
        return await self.get_amount(code, user_id) >= amount

    async def add(self, user_id: int, code: str, amount: int = 1) -> None:
        if amount < 0:
            logger.warning(
                "Некорректное количество предмета: code=%r amount=%s user=%s",
                code,
                amount,
                user_id,
            )
            raise ValueError("Количество должно быть >= 0")

        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)
            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)",
                    code,
                    user_id,
                )
                raise ItemNotFoundError(code)

            await UserItemRepository(session).add_amount(user_id, item.id, amount)

        logger.debug(
            "Предмет выдан: user=%s code=%s amount=%s",
            user_id,
            code,
            amount,
        )

    async def remove(self, user_id: int, code: str, amount: int = 1) -> None:
        if amount < 0:
            logger.warning(
                "Некорректное количество предмета: code=%r amount=%s user=%s",
                code,
                amount,
                user_id,
            )
            raise ValueError("Количество должно быть >= 0")

        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)
            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)",
                    code,
                    user_id,
                )
                raise ItemNotFoundError(code)

            await UserItemRepository(session).remove_amount(user_id, item.id, amount)

        logger.debug(
            "Предмет списан: user=%s code=%s amount=%s",
            user_id,
            code,
            amount,
        )

    async def is_active(self, user_id: int, code: str) -> bool:
        async with self.session() as session:
            user_item = await UserItemRepository(session).get_user_item_by_code(
                user_id, code
            )
            return user_item is not None and user_item.active

    async def activate(self, user_id: int, code: str) -> None:
        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)
            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)",
                    code,
                    user_id,
                )
                raise ItemNotFoundError(code)

            await UserItemRepository(session).set_active(user_id, item.id, True)

        logger.debug("Предмет активирован: user=%s code=%s", user_id, code)

    async def deactivate(self, user_id: int, code: str) -> None:
        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)
            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)",
                    code,
                    user_id,
                )
                raise ItemNotFoundError(code)

            user_items = UserItemRepository(session)
            await user_items.set_active(user_id, item.id, False)
            await user_items.remove_amount(user_id, item.id, 1)

        logger.debug("Предмет деактивирован: user=%s code=%s", user_id, code)
