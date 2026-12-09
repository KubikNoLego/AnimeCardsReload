import logging

from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.services.abstract import Service
from animecards.database.models.titles import Title, UserTitle
from animecards.database.repositories import TitleRepository, UserTitleRepository
from animecards.schemas.titles import TitleBuffs

logger = logging.getLogger(__name__)


class TitleService(Service):
    async def get_title(
        self, title_id: int, *, session: AsyncSession | None = None
    ) -> Title | None:
        if session is not None:
            return await self._get_title(session, title_id)

        async with self.session() as db_session:
            return await self._get_title(db_session, title_id)

    async def _get_title(self, session: AsyncSession, title_id: int) -> Title | None:
        return await TitleRepository(session).find_by_id(title_id)

    async def find_droppable(
        self, *, session: AsyncSession | None = None
    ) -> list[Title]:
        if session is not None:
            return await self._find_droppable(session)

        async with self.session() as db_session:
            return await self._find_droppable(db_session)

    async def _find_droppable(self, session: AsyncSession) -> list[Title]:
        return await TitleRepository(session).find_droppable()

    async def find_by_rarity(
        self, rarity_id: int, *, session: AsyncSession | None = None
    ) -> list[Title]:
        if session is not None:
            return await self._find_by_rarity(session, rarity_id)

        async with self.session() as db_session:
            return await self._find_by_rarity(db_session, rarity_id)

    async def _find_by_rarity(
        self, session: AsyncSession, rarity_id: int
    ) -> list[Title]:
        return await TitleRepository(session).find_by_rarity(rarity_id)

    async def create_title(
        self,
        title: str,
        buffs: TitleBuffs,
        rarity_id: int,
        droppable: bool = True,
        *,
        session: AsyncSession | None = None,
    ) -> Title:
        if session is not None:
            return await self._create_title(session, title, buffs, rarity_id, droppable)

        async with self.session() as db_session:
            return await self._create_title(
                db_session, title, buffs, rarity_id, droppable
            )

    async def _create_title(
        self,
        session: AsyncSession,
        title: str,
        buffs: TitleBuffs,
        rarity_id: int,
        droppable: bool,
    ) -> Title:
        created = await TitleRepository(session).create_title(
            title, buffs, rarity_id, droppable
        )
        logger.info("Создан титул: id=%s title=%r", created.id, created.title)
        return created

    async def set_droppable(
        self,
        title_id: int,
        droppable: bool,
        *,
        session: AsyncSession | None = None,
    ) -> bool:
        if session is not None:
            return await self._set_droppable(session, title_id, droppable)

        async with self.session() as db_session:
            return await self._set_droppable(db_session, title_id, droppable)

    async def _set_droppable(
        self, session: AsyncSession, title_id: int, droppable: bool
    ) -> bool:
        current = await TitleRepository(session).set_droppable(title_id, droppable)
        logger.info("Титул id=%s droppable=%s", title_id, droppable)
        return current

    async def get_user_titles(
        self, user_id: int, *, session: AsyncSession | None = None
    ) -> list[UserTitle]:
        if session is not None:
            return await self._get_user_titles(session, user_id)

        async with self.session() as db_session:
            return await self._get_user_titles(db_session, user_id)

    async def _get_user_titles(
        self, session: AsyncSession, user_id: int
    ) -> list[UserTitle]:
        return await UserTitleRepository(session).find_by_user(user_id)

    async def has_title(
        self, user_id: int, title_id: int, *, session: AsyncSession | None = None
    ) -> bool:
        if session is not None:
            return await self._has_title(session, user_id, title_id)

        async with self.session() as db_session:
            return await self._has_title(db_session, user_id, title_id)

    async def _has_title(
        self, session: AsyncSession, user_id: int, title_id: int
    ) -> bool:
        return (
            await UserTitleRepository(session).find_user_title(user_id, title_id)
            is not None
        )

    async def grant_title(
        self,
        user_id: int,
        title_id: int,
        *,
        session: AsyncSession | None = None,
    ) -> UserTitle | None:
        if session is not None:
            return await self._grant_title(session, user_id, title_id)

        async with self.session() as db_session:
            return await self._grant_title(db_session, user_id, title_id)

    async def _grant_title(
        self, session: AsyncSession, user_id: int, title_id: int
    ) -> UserTitle | None:
        granted = await UserTitleRepository(session).grant_title(user_id, title_id)
        logger.info("Выдан титул: user=%s title_id=%s", user_id, title_id)
        return granted
