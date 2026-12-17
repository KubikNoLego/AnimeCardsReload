import logging
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.exceptions import UserNotFound
from animecards.database.models import Profile, User
from animecards.database.repositories import UserRepository

from .abstract import Service

logger = logging.getLogger(__name__)


class UserService(Service):
    async def get_user(self, user_id: int) -> User | None:
        async with self.session() as session:
            return await UserRepository(session).find_by_id(user_id)

    async def create_or_update(
        self, user_id: int, username: str | None, name: str
    ) -> Literal["created", "updated"]:
        async with self.session() as session:
            repo = UserRepository(session)
            user = await repo.find_by_id(user_id)

            if not user:
                user = self._create_user(session, user_id, username, name)
                session.add(user)
                await session.flush()
                return "created"
            else:
                await self._update_user(session, user_id, username, name)
                return "updated"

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

        logger.debug(
            "Обновлен пользователь: id=%s username=%r name=%r", user_id, username, name
        )
        return user

    async def add_balance(
        self,
        user_id: int,
        amount: int,
        *,
        session: AsyncSession | None = None,
    ) -> int:
        """Начисляет йены и возвращает новый баланс.

        :param session: внешняя транзакция. Если передана, операция
            выполняется в ней — без отдельного коммита; иначе
            открывается собственная сессия.
        """
        if amount < 0:
            raise ValueError("Сумма для начисления не может быть отрицательной")

        if session is not None:
            return await self._add_balance(session, user_id, amount)

        async with self.session() as own_session:
            return await self._add_balance(own_session, user_id, amount)

    async def _add_balance(
        self, session: AsyncSession, user_id: int, amount: int
    ) -> int:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(balance=User.balance + amount)
            .returning(User.balance)
        )
        result = await session.execute(stmt)
        balance = result.scalar_one_or_none()

        if balance is None:
            logger.warning("Начисление баланса: пользователь не найден id=%s", user_id)
            raise UserNotFound(user_id)

        logger.debug(
            "Начисление баланса: user=%s amount=%s balance=%s",
            user_id,
            amount,
            balance,
        )
        return balance

    async def remove_balance(
        self,
        user_id: int,
        amount: int,
        *,
        session: AsyncSession | None = None,
    ) -> int:
        """Списывает йены и возвращает новый баланс.

        :param session: внешняя транзакция. Если передана, операция
            выполняется в ней — без отдельного коммита; иначе
            открывается собственная сессия.
        """
        if amount < 0:
            raise ValueError("Сумма для списания не может быть отрицательной")

        if session is not None:
            return await self._remove_balance(session, user_id, amount)

        async with self.session() as own_session:
            return await self._remove_balance(own_session, user_id, amount)

    async def _remove_balance(
        self, session: AsyncSession, user_id: int, amount: int
    ) -> int:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(balance=User.balance - amount)
            .returning(User.balance)
        )
        result = await session.execute(stmt)
        balance = result.scalar_one_or_none()

        if balance is None:
            logger.warning("Списание баланса: пользователь не найден id=%s", user_id)
            raise UserNotFound(user_id)

        logger.debug(
            "Списание баланса: user=%s amount=%s balance=%s",
            user_id,
            amount,
            balance,
        )
        return balance

    async def update_next_open(self, user_id: int, time: datetime) -> datetime:
        now = datetime.now(UTC)

        if now < time:
            raise ValueError("Время не должно быть прошедшим")

        logger.debug(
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
            return user

    async def update_user(self, user_id: int, username: str | None, name: str) -> User:
        async with self.session() as session:
            return await self._update_user(session, user_id, username, name)
