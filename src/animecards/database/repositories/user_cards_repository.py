import logging
from datetime import UTC, datetime

from sqlalchemy import func, select

from ..models import UserCard
from .base import Repository

logger = logging.getLogger(__name__)


class UserCardsRepository(Repository):
    model = UserCard

    async def find_by_id(self, entry_id: int) -> UserCard | None:
        entries = await self.filter(self.model.id == entry_id)
        return entries[0] if entries else None

    async def find_by_user(self, user_id: int) -> list[UserCard]:
        return await self.filter(self.model.user_id == user_id)

    async def find_user_card(
        self, user_id: int, card_id: int, shiny: bool = False
    ) -> list[UserCard]:
        return await self.filter(
            self.model.user_id == user_id,
            self.model.card_id == card_id,
            self.model.shiny == shiny,
        )

    async def count_by_user(self, user_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(self.model)
            .where(self.model.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def count_unique_cards(self, user_id: int) -> int:
        """Количество уникальных ``card_id`` в инвентаре пользователя."""
        stmt = select(func.count(func.distinct(self.model.card_id))).where(
            self.model.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def add_card(
        self, user_id: int, card_id: int, shiny: bool = False
    ) -> UserCard:
        entry = self.model(
            user_id=user_id,
            card_id=card_id,
            shiny=shiny,
            obtained_at=datetime.now(UTC),
        )
        self.session.add(entry)
        await self.session.flush()
        logger.info(
            "Карта получена пользователем: user=%s card=%s shiny=%s",
            user_id,
            card_id,
            shiny,
        )
        return entry

    async def remove_card(self, entry_id: int) -> None:
        entry = await self.find_by_id(entry_id)

        if entry is None:
            logger.warning(
                "Удаление карты из инвентаря: запись не найдена id=%s", entry_id
            )
            raise LookupError(f"Запись инвентаря с id={entry_id} не найдена")

        await self.session.delete(entry)
        await self.session.flush()
        logger.debug("Удалена запись из инвентаря: id=%s", entry_id)
