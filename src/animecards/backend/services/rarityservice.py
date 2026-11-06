import logging

from animecards.database.models.cards import Rarity
from animecards.database.repositories.rarity_repository import RarityRepository

from .abstract import Service


logger = logging.getLogger(__name__)


class RarityService(Service):

    async def get_rarities(self) -> list[Rarity] | None:
        """Возвращает list всех редкостей"""
        logger.debug("Получение всех редкостей")
        async with self.session() as session:
            return await RarityRepository(session).list_all()
