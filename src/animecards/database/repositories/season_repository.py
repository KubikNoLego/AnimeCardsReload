import logging
from datetime import date

from sqlalchemy import and_, func, select, update
from sqlalchemy.orm import selectinload

from ..models import Season
from ..models.users import UserSeason
from .base import Repository

logger = logging.getLogger(__name__)


class SeasonRepository(Repository):
    model = Season

    async def find_by_id(self, season_id: int) -> Season | None:
        seasons = await self.filter(self.model.id == season_id)
        return seasons[0] if seasons else None

    async def get_active(self, on_date: date | None = None) -> Season | None:
        today = on_date or date.today()
        stmt = select(self.model).where(
            and_(
                self.model.started_at <= today,
                self.model.ended_at >= today,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_finished(self, season_id: int) -> bool:
        """Идемпотентно помечает сезон завершённым.

        Возвращает ``True``, если сезон ещё не был обработан (условный
        UPDATE срабатывает один раз); иначе ``False``.
        """
        stmt = (
            update(self.model)
            .where(
                self.model.id == season_id,
                self.model.finished_at.is_(None),
            )
            .values(finished_at=func.now())
        )
        result = await self.session.execute(stmt)
        return result.rowcount == 1

    async def get_latest_finished(self) -> Season | None:
        """Последний завершённый (обработанный) сезон по дате окончания."""
        stmt = (
            select(self.model)
            .where(self.model.finished_at.is_not(None))
            .order_by(self.model.ended_at.desc(), self.model.id.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_unfinished_ended(self, on_date: date | None = None) -> list[Season]:
        """Сезоны, уже завершившиеся по дате, но ещё не обработанные."""
        today = on_date or date.today()
        stmt = (
            select(self.model)
            .where(
                self.model.ended_at < today,
                self.model.finished_at.is_(None),
            )
            .order_by(self.model.ended_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_season(
        self,
        name: str,
        banner_id: int,
        started_at: date,
        ended_at: date,
    ) -> Season:
        if ended_at < started_at:
            raise ValueError("Дата окончания раньше даты начала сезона")

        season = self.model(
            name=name,
            banner_id=banner_id,
            started_at=started_at,
            ended_at=ended_at,
        )
        self.session.add(season)
        await self.session.flush()
        logger.info(
            "Создан сезон: id=%s name=%r banner_id=%s", season.id, name, banner_id
        )
        return season


class UserSeasonRepository(Repository):
    model = UserSeason

    async def find_season(self, user_id: int, season_id: int) -> UserSeason | None:
        stmt = select(self.model).where(
            and_(
                self.model.user_id == user_id,
                self.model.season_id == season_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create(self, user_id: int, season_id: int) -> UserSeason:
        entry = await self.find_season(user_id, season_id)

        if entry is not None:
            return entry

        entry = self.model(user_id=user_id, season_id=season_id)
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def add_stats(
        self,
        user_id: int,
        season_id: int,
        balance: int = 0,
        wins: int = 0,
        contribution: int = 0,
        opens: int = 0,
    ) -> UserSeason:
        await self.get_or_create(user_id, season_id)

        stmt = (
            update(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.season_id == season_id,
            )
            .values(
                balance=self.model.balance + balance,
                wins=self.model.wins + wins,
                contribution=self.model.contribution + contribution,
                opens=self.model.opens + opens,
            )
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        updated = result.scalar_one_or_none()

        if updated is None:
            raise LookupError(
                f"Статистика сезона id={season_id} "
                f"для пользователя id={user_id} не найдена"
            )

        return updated

    async def top_by_season(self, season_id: int, limit: int = 10) -> list[UserSeason]:
        stmt = (
            select(self.model)
            .where(self.model.season_id == season_id)
            .order_by(
                self.model.balance.desc(),
                self.model.wins.desc(),
            )
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def leaderboard(
        self, season_id: int, limit: int | None = None
    ) -> list[UserSeason]:
        """Рейтинг сезона только по победам (сортировка «1224» вычисляется выше).

        Победители ничьих делят место; дополнительные показатели не
        используются. Для стабильного порядка при равных победах
        вторичная сортировка по ``user_id``.
        """
        stmt = (
            select(self.model)
            .where(
                self.model.season_id == season_id,
                self.model.wins > 0,
            )
            .options(selectinload(self.model.user))
            .order_by(
                self.model.wins.desc(),
                self.model.user_id,
            )
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
