import logging
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from animecards.database.models import User
from animecards.database.repositories import UserRepository

from .abstract import Service


logger = logging.getLogger(__name__)


class UserService(Service):

    async def get_user(self, user_id: int) -> User | None:
        logger.debug("Получение пользователя по id=%s", user_id)
        async with self.session() as session:
            return await UserRepository(session).find_by_id(user_id)

    async def create_or_update(
        self, user_id: int, username: str | None, name: str
    ) -> None:
        async with self.session() as session:
            repo = UserRepository(session)
            user = await repo.find_by_id(user_id)

            if not user:
                logger.info("Создание пользователя: id=%s username=%r name=%r", user_id, username, name)
                await repo.create_user(user_id, username, name)
            else:
                logger.debug("Обновление пользователя: id=%s username=%r name=%r", user_id, username, name)
            await repo.update_user(user_id, username, name)

    async def add_balance(self, user_id: int, amount: int) -> int:
        logger.info("Начисление баланса: user=%s amount=%s", user_id, amount)
        async with self.session() as session:
            return await UserRepository(session).add_balance(user_id, amount)

    async def remove_balance(self, user_id: int, amount: int) -> int:
        logger.info("Списание баланса: user=%s amount=%s", user_id, amount)
        async with self.session() as session:
            return await UserRepository(session).remove_balance(user_id, amount)

    async def update_last_open(self, user_id: int, time: datetime) -> datetime:
        logger.info("Обновление last_open для пользователя: user=%s time=%s", user_id, time)
        async with self.session() as session:
            return await UserRepository(session).update_last_open(user_id, time)

