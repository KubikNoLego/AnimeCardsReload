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
        logger.debug(
            "Записано открытие баннера: user=%s banner=%s card=%s shiny=%s",
            user_id,
            banner_id,
            card_id,
            shiny,
        )
        return entry

    async def add_openings(
        self,
        user_id: int,
        banner_id: int,
        cards: list[tuple[int, bool]],
    ) -> None:
        self.session.add_all(
            [
                self.model(
                    user_id=user_id,
                    banner_id=banner_id,
                    card_id=card_id,
                    shiny=shiny,
                )
                for card_id, shiny in cards
            ]
        )
        logger.debug(
            "Записана история гачи: user=%s banner=%s cards=%s",
            user_id,
            banner_id,
            len(cards),
        )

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
