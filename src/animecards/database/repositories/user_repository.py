import logging
from datetime import datetime, timezone

from sqlalchemy import update

from ..models import Profile, User

from .base import Repository

logger = logging.getLogger(__name__)

class UserRepository(Repository):
    model = User

    async def find_by_id(self, user_id: int) -> User | None:
        logger.debug("Поиск пользователя по id=%s", user_id)
        users = await self.filter(self.model.id == user_id)
        return users[0] if users else None

    async def add_balance(self, user_id: int, amount: int) -> int:
        if amount < 0:
            raise ValueError("Сумма для начисления не может быть отрицательной")

        logger.info("Начисление баланса пользователю: user=%s amount=%s", user_id, amount)
        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(balance=self.model.balance + amount)
            .returning(self.model.balance)
        )
        result = await self.session.execute(stmt)
        balance = result.scalar_one_or_none()

        if balance is None:
            logger.warning("Начисление баланса: пользователь не найден id=%s", user_id)
            raise LookupError(f"Пользователь с id={user_id} не найден")

        return balance

    async def remove_balance(self, user_id: int, amount: int) -> int:
        if amount < 0:
            raise ValueError("Сумма для списания не может быть отрицательной")

        logger.info("Списание баланса пользователю: user=%s amount=%s", user_id, amount)
        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(balance=self.model.balance - amount)
            .returning(self.model.balance)
        )
        result = await self.session.execute(stmt)
        balance = result.scalar_one_or_none()

        if balance is None:
            logger.warning("Списание баланса: пользователь не найден id=%s", user_id)
            raise LookupError(f"Пользователь с id={user_id} не найден")

        return balance

    async def update_last_open(self, user_id: int, time: datetime) -> datetime:

        now = datetime.now(timezone.utc)

        if now < time:
            raise ValueError("Время не должно быть прошедшим")

        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(last_open_at = time)
            .returning(self.model.last_open_at)
        )

        result = await self.session.execute(stmt)
        last_open_at = result.scalar_one_or_none()

        if last_open_at is None:
            logger.warning("Обновление last_open: пользователь не найден id=%s", user_id)
            raise LookupError(f"Пользователь с id={user_id} не найден")

        return last_open_at

    async def create_user(
        self, user_id: int, username: str | None, name: str
    ) -> User:

        user = self.model(
            id=user_id,
            username=username,
            name=name,
            profile=Profile(
                joined=datetime.now(timezone.utc),
            ),
        )
        self.session.add(user)
        await self.session.flush()
        logger.info("Создан пользователь: id=%s username=%r name=%r", user_id, username, name)
        return user

    async def update_user(
        self, user_id: int, username: str | None, name: str
    ) -> User:
        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(username=username, name=name)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()

        if user is None:
            logger.warning("Обновление пользователя: пользователь не найден id=%s", user_id)
            raise LookupError(f"Пользователь с id={user_id} не найден")

        logger.info("Обновлен пользователь: id=%s username=%r name=%r", user_id, username, name)
        return user

