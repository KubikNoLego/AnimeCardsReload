import logging

from animecards.database.models.cards import Verse
from animecards.database.repositories.verse_repository import VerseRepository

from .abstract import Service


logger = logging.getLogger(__name__)


class VerseService(Service):

    async def get_verses(self) -> list[Verse]:
        """Возвращает list всех вселенных"""
        logger.debug("Получение всех вселенных")
        async with self.session() as session:
            return await VerseRepository(session).list_all()
