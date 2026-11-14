from datetime import date

from sqlalchemy import select

from animecards.backend.services.bannerservice import BannerService
from animecards.database.models import Banner, Season, UserSeason
from animecards.database.repositories import SeasonRepository, UserSeasonRepository

from .abstract import Service


class SeasonService(Service):
    async def find_by_id(self, season_id: int) -> Season | None:
        async with self.session() as session:
            return await SeasonRepository(session).find_by_id(season_id)

    async def get_active(self, on_date: date | None = None) -> Season | None:
        async with self.session() as session:
            return await SeasonRepository(session).get_active(on_date)

    async def get_active_season(self, on_date: date | None = None) -> Season | None:
        return await self.get_active(on_date)

    async def get_active_banners(self, on_date: date | None = None) -> list[Banner]:
        async with self.session() as session:
            standard_banner = await session.scalar(
                select(Banner).where(
                    Banner.id == BannerService.STANDARD_BANNER_ID
                )
            )
            if standard_banner is None:
                raise LookupError("Стандартный баннер не найден")

            active_season = await SeasonRepository(session).get_active(on_date)
            if active_season is None:
                return [standard_banner]

            season_banner = await session.scalar(
                select(Banner).where(Banner.id == active_season.banner_id)
            )
            if season_banner is None:
                raise LookupError(
                    f"Баннер сезона id={active_season.id} не найден"
                )

            if season_banner.id == standard_banner.id:
                return [standard_banner]
            return [standard_banner, season_banner]

    async def create_season(
        self,
        name: str,
        banner_id: int,
        started_at: date,
        ended_at: date,
    ) -> Season:
        async with self.session() as session:
            return await SeasonRepository(session).create_season(
                name=name,
                banner_id=banner_id,
                started_at=started_at,
                ended_at=ended_at,
            )

    async def get_user_season(self, user_id: int, season_id: int) -> UserSeason | None:
        async with self.session() as session:
            return await UserSeasonRepository(session).find_season(user_id, season_id)

    async def get_or_create_user_season(
        self, user_id: int, season_id: int
    ) -> UserSeason:
        async with self.session() as session:
            return await UserSeasonRepository(session).get_or_create(user_id, season_id)

    async def add_user_stats(
        self,
        user_id: int,
        season_id: int,
        balance: int = 0,
        wins: int = 0,
        contribution: int = 0,
        opens: int = 0,
    ) -> UserSeason:
        async with self.session() as session:
            return await UserSeasonRepository(session).add_stats(
                user_id=user_id,
                season_id=season_id,
                balance=balance,
                wins=wins,
                contribution=contribution,
                opens=opens,
            )

    async def top_by_season(self, season_id: int, limit: int = 10) -> list[UserSeason]:
        async with self.session() as session:
            return await UserSeasonRepository(session).top_by_season(
                season_id=season_id,
                limit=limit,
            )
