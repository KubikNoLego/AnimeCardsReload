import logging
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.exceptions import UserNotFound
from animecards.database.models import Profile, User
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
                logger.info(
                    "Создание пользователя: id=%s username=%r name=%r",
                    user_id,
                    username,
                    name,
                )
                user = self._create_user(session, user_id, username, name)
                session.add(user)
                await session.flush()
            else:
                logger.debug(
                    "Обновление пользователя: id=%s username=%r name=%r",
                    user_id,
                    username,
                    name,
                )
                await self._update_user(session, user_id, username, name)

    @staticmethod
    def _create_user(
        session: AsyncSession, user_id: int, username: str | None, name: str
    ) -> User:
        user = User(
            id=user_id,
            username=username,
            name=name,
            profile=Profile(
                joined=datetime.now(UTC),
            ),
        )
        logger.info(
            "Создан пользователь: id=%s username=%r name=%r", user_id, username, name
        )
        return user

    @staticmethod
    async def _update_user(
        session: AsyncSession, user_id: int, username: str | None, name: str
    ) -> User:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(username=username, name=name)
            .returning(User)
        )
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()

        if user is None:
            logger.warning(
                "Обновление пользователя: пользователь не найден id=%s", user_id
            )
            raise UserNotFound(user_id)

        logger.info(
            "Обновлен пользователь: id=%s username=%r name=%r", user_id, username, name
        )
        return user

    async def add_balance(self, user_id: int, amount: int) -> int:
        if amount < 0:
            raise ValueError("Сумма для начисления не может быть отрицательной")

        logger.info("Начисление баланса: user=%s amount=%s", user_id, amount)
        async with self.session() as session:
            stmt = (
                update(User)
                .where(User.id == user_id)
                .values(balance=User.balance + amount)
                .returning(User.balance)
            )
            result = await session.execute(stmt)
            balance = result.scalar_one_or_none()

            if balance is None:
                logger.warning(
                    "Начисление баланса: пользователь не найден id=%s", user_id
                )
                raise UserNotFound(user_id)

            return balance

    async def remove_balance(self, user_id: int, amount: int) -> int:
        if amount < 0:
            raise ValueError("Сумма для списания не может быть отрицательной")

        logger.info("Списание баланса: user=%s amount=%s", user_id, amount)
        async with self.session() as session:
            stmt = (
                update(User)
                .where(User.id == user_id)
                .values(balance=User.balance - amount)
                .returning(User.balance)
            )
            result = await session.execute(stmt)
            balance = result.scalar_one_or_none()

            if balance is None:
                logger.warning(
                    "Списание баланса: пользователь не найден id=%s", user_id
                )
                raise UserNotFound(user_id)

            return balance

    async def update_next_open(self, user_id: int, time: datetime) -> datetime:
        now = datetime.now(UTC)

        if now < time:
            raise ValueError("Время не должно быть прошедшим")

        logger.info(
            "Обновление next_open_at для пользователя: user=%s time=%s", user_id, time
        )
        async with self.session() as session:
            stmt = (
                update(User)
                .where(User.id == user_id)
                .values(next_open_at=time)
                .returning(User.next_open_at)
            )

            result = await session.execute(stmt)
            next_open_at = result.scalar_one_or_none()

            if next_open_at is None:
                logger.warning(
                    "Обновление next_open_at: пользователь не найден id=%s", user_id
                )
                raise UserNotFound(user_id)

            return next_open_at

    async def create_user(self, user_id: int, username: str | None, name: str) -> User:
        async with self.session() as session:
            user = self._create_user(session, user_id, username, name)
            session.add(user)
            await session.flush()
            logger.info(
                "Создан пользователь: id=%s username=%r name=%r",
                user_id,
                username,
                name,
            )
            return user

    async def update_user(self, user_id: int, username: str | None, name: str) -> User:
        async with self.session() as session:
            return await self._update_user(session, user_id, username, name)
