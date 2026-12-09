import logging

from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.services.abstract import Service
from animecards.database.models.gacha_history import GachaHistory
from animecards.database.repositories.gacha_history_repository import (
    GachaHistoryRepository,
)

from .results import CardsResult

logger = logging.getLogger(__name__)


class GachaHistoryService(Service):
    async def record_openings(
        self,
        user_id: int,
        banner_id: int,
        cards: CardsResult,
        *,
        session: AsyncSession | None = None,
    ) -> None:
        entries = [(card.id, shiny) for card, shiny in cards]

        if not entries:
            return

        if session is not None:
            await GachaHistoryRepository(session).add_openings(
                user_id,
                banner_id,
                entries,
            )
            return

        async with self.session() as db_session:
            await GachaHistoryRepository(db_session).add_openings(
                user_id,
                banner_id,
                entries,
            )

        logger.debug(
            "История гачи записана: user=%s banner=%s cards=%s",
            user_id,
            banner_id,
            len(entries),
        )

    async def get_user_history(
        self,
        user_id: int,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> list[GachaHistory]:
        if limit < 1:
            raise ValueError("Лимит должен быть больше нуля")

        if offset < 0:
            raise ValueError("Смещение не может быть отрицательным")

        async with self.session() as session:
            return await GachaHistoryRepository(session).find_by_user(
                user_id,
                limit=limit,
                offset=offset,
            )
