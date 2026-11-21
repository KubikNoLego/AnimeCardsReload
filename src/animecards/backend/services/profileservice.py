
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.services.abstract import Service
from animecards.database.models.titles import Title
from animecards.database.repositories import ProfileRepository

logger = logging.getLogger(__name__)


class ProfileService(Service):
    async def get_title(
        self, user_id: int, *, session: AsyncSession | None = None
    ) -> Title | None:
        if session is not None:
            return await self._get_title(session, user_id)

        async with self.session() as session:
            return await self._get_title(session, user_id)

    async def _get_title(self, session: AsyncSession, user_id: int) -> Title | None:
        profile = await ProfileRepository(session).find_by_id(user_id)
        if profile is None:
            raise LookupError(f"Профиль с id={user_id} не найден")
        return profile.title

    async def set_title(
        self,
        user_id: int,
        title_id: int | None,
        *,
        session: AsyncSession | None = None,
    ) -> int | None:
        if session is not None:
            return await self._set_title(session, user_id, title_id)

        async with self.session() as session:
            return await self._set_title(session, user_id, title_id)

    async def _set_title(
        self, session: AsyncSession, user_id: int, title_id: int | None
    ) -> int | None:
        current_id = await ProfileRepository(session).set_title(user_id, title_id)
        logger.info(
            "Установлен титул профилю: user=%s title=%s", user_id, title_id
        )
        return current_id