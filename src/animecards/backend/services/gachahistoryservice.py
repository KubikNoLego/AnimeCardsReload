"""Сервис для записи и получения истории открытий."""

from sqlalchemy.ext.asyncio import AsyncSession

from animecards.database.models import GachaHistory
from animecards.database.repositories import GachaHistoryRepository

from .abstract import Service


class GachaHistoryService(Service):
    async def record_opening(
        self,
        user_id: int,
        banner_id: int,
        card_id: int,
        shiny: bool,
        *,
        session: AsyncSession | None = None,
    ) -> GachaHistory:
        if session is not None:
            return await GachaHistoryRepository(session).add_opening(
                user_id, banner_id, card_id, shiny
            )

        async with self.session() as db_session:
            return await GachaHistoryRepository(db_session).add_opening(
                user_id, banner_id, card_id, shiny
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
                user_id, limit=limit, offset=offset
            )
