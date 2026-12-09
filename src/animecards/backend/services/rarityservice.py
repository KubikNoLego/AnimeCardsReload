import logging

from sqlalchemy.ext.asyncio import AsyncSession

from animecards.database.models.cards import Rarity
from animecards.database.repositories.rarity_repository import RarityRepository

from .abstract import Service

logger = logging.getLogger(__name__)


class RarityService(Service):
    async def get_rarities(
        self, *, session: AsyncSession | None = None
    ) -> list[Rarity]:
        """Возвращает list всех редкостей"""
        logger.debug("Получение всех редкостей")
        if session is not None:
            return await RarityRepository(session).list_all()

        async with self.session() as db_session:
            return await RarityRepository(db_session).list_all()
