from collections.abc import Sequence

from sqlalchemy import select

from ..models.season_results import SeasonResult
from .base import Repository


class SeasonResultRepository(Repository):
    model = SeasonResult

    async def get_by_season(
        self,
        season_id: int,
        limit: int | None = None,
    ) -> list[SeasonResult]:
        stmt = (
            select(self.model)
            .where(self.model.season_id == season_id)
            .order_by(self.model.place, self.model.user_id)
        )
        if limit is not None:
            stmt = stmt.limit(limit)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def bulk_create(self, results: Sequence[SeasonResult]) -> list[SeasonResult]:
        self.session.add_all(results)
        await self.session.flush()

        return list(results)
