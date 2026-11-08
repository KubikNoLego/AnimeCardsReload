import logging

from sqlalchemy import select

from ..models import GachaHistory
from .base import Repository

logger = logging.getLogger(__name__)


class GachaHistoryRepository(Repository):
    model = GachaHistory

    async def add_opening(
        self,
        user_id: int,
        banner_id: int,
        card_id: int,
        shiny: bool,
    ) -> GachaHistory:
        entry = self.model(
            user_id=user_id,
            banner_id=banner_id,
            card_id=card_id,
            shiny=shiny,
        )
        self.session.add(entry)
        await self.session.flush()
        logger.info(
            "Записано открытие баннера: user=%s banner=%s card=%s shiny=%s",
            user_id, banner_id, card_id, shiny,
        )
        return entry

    async def find_by_user(
        self,
        user_id: int,
        *,
        limit: int,
        offset: int = 0,
    ) -> list[GachaHistory]:
        stmt = (
            select(self.model)
            .where(self.model.user_id == user_id)
            .order_by(self.model.opened_at.desc(), self.model.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
