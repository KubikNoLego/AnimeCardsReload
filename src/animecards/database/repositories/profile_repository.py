
import logging
from dataclasses import dataclass
from datetime import date

from sqlalchemy import Integer, and_, case, func, or_, select, update

from animecards.database.models import Card, Season, UserCards, UserSeason
from animecards.database.models.backgrounds import UserBackground
from animecards.database.models.titles import UserTitle
from animecards.database.models.users import Profile
from animecards.database.repositories.base import Repository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class CollectionStats:

    owned_unique: int
    total_cards: int
    shiny_count: int
    total_value: int


class ProfileRepository(Repository):
    model = Profile

    async def find_by_id(self, user_id: int) -> Profile | None:
        logger.debug("Поиск профиля по id=%s", user_id)
        profiles = await self.filter(self.model.id == user_id)
        return profiles[0] if profiles else None

    async def set_title(self, user_id: int, title_id: int | None) -> int | None:
        if title_id is not None:
            stmt = select(UserTitle.id).where(
                UserTitle.user_id == user_id,
                UserTitle.title_id == title_id,
            )
            result = await self.session.execute(stmt)
            if result.scalar_one_or_none() is None:
                raise LookupError(
                    f"Титул с id={title_id} не получен пользователем с id={user_id}"
                )
        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(title_id=title_id)
            .returning(self.model.title_id)
        )
        result = await self.session.execute(stmt)
        current_id = result.scalar_one_or_none()

        if current_id is None and title_id is not None:
            raise LookupError(f"Профиль с id={user_id} не найден")

        logger.info("Установлен титул профилю: user=%s title=%r", user_id, title_id)
        return current_id

    async def set_background(self, user_id: int, background_id: int) -> int:
        stmt = select(UserBackground.id).where(
            UserBackground.user_id == user_id,
            UserBackground.background_id == background_id,
        )
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none() is None:
            raise LookupError(
                f"Фон с id={background_id} не принадлежит пользователю с id={user_id}"
            )

        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(background_id=background_id)
            .returning(self.model.background_id)
        )
        result = await self.session.execute(stmt)
        current = result.scalar_one_or_none()

        if current is None:
            logger.warning("Установка фона: профиль не найден id=%s", user_id)
            raise LookupError(f"Профиль с id={user_id} не найден")

        logger.info("Установлен фон профилю: user=%s background=%s", user_id, background_id)
        return current

    async def reset_title(self, user_id: int) -> None:
        stmt = (
            update(self.model)
            .where(self.model.id == user_id)
            .values(title_id=None)
        )
        result = await self.session.execute(stmt)
        if result.rowcount == 0:
            logger.warning("Сброс титула: профиль не найден id=%s", user_id)
            raise LookupError(f"Профиль с id={user_id} не найден")

        logger.info("Сброшен титул профилю: user=%s", user_id)

    async def get_collection_stats(self, user_id: int) -> CollectionStats:
        logger.debug("Подсчёт статистики коллекции: user=%s", user_id)
        stmt = (
            select(
                func.count(func.distinct(UserCards.card_id)),
                func.coalesce(
                    func.sum(UserCards.shiny.cast(Integer)), 0
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                UserCards.shiny == True,
                                func.cast(Card.value * 1.5, Integer),
                            ),
                            else_=Card.value,
                        )
                    ),
                    0,
                ),
            )
            .select_from(UserCards)
            .join(Card, Card.id == UserCards.card_id)
            .where(UserCards.user_id == user_id)
        )
        result = await self.session.execute(stmt)
        owned_unique, shiny_count, total_value = result.one()

        total_stmt = select(func.count()).select_from(Card)
        total_result = await self.session.execute(total_stmt)
        total_cards = total_result.scalar_one()

        return CollectionStats(
            owned_unique=owned_unique,
            total_cards=total_cards,
            shiny_count=shiny_count,
            total_value=total_value,
        )

    async def get_active_season(self) -> Season | None:
        today = date.today()
        stmt = select(Season).where(
            and_(Season.started_at <= today, Season.ended_at >= today)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_season(
        self, user_id: int, season_id: int
    ) -> UserSeason | None:
        stmt = select(UserSeason).where(
            and_(
                UserSeason.user_id == user_id,
                UserSeason.season_id == season_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_season_position(
        self, user_id: int, season_id: int
    ) -> int | None:
        mine_stmt = select(UserSeason).where(
            and_(
                UserSeason.user_id == user_id,
                UserSeason.season_id == season_id,
            )
        )
        mine = (await self.session.execute(mine_stmt)).scalar_one_or_none()

        if mine is None:
            return None

        better_stmt = (
            select(func.count())
            .select_from(UserSeason)
            .where(
                UserSeason.season_id == season_id,
                or_(
                    UserSeason.balance > mine.balance,
                    and_(
                        UserSeason.balance == mine.balance,
                        UserSeason.wins > mine.wins,
                    ),
                ),
            )
        )
        better = (await self.session.execute(better_stmt)).scalar_one()

        return better + 1
