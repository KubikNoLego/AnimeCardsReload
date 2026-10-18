import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.bot.models.profile import (
    CommonStats,
    ProfileClientRequest,
    SeasonStats,
)
from animecards.database.models import Profile, Season, User, UserSeason
from animecards.database.repositories import (
    CollectionStats,
    ProfileRepository,
    UserRepository,
)

from .abstract import Service
from .clients.profileclient import ProfileServiceClient


logger = logging.getLogger(__name__)


class ProfileService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        client: ProfileServiceClient | None = None,
    ) -> None:
        super().__init__(sessionmaker)
        self.client = client or ProfileServiceClient()

    async def get_profile_card(
        self,
        user_id: int,
        *,
        avatar: Path | str | None = None,
    ) -> tuple[bytes, str]:
        logger.info("Получение профиля пользователя: user=%s", user_id)
        async with self.session() as session:
            user_repo = UserRepository(session)
            profile_repo = ProfileRepository(session)

            user = await user_repo.find_by_id(user_id)

            if user is None:
                raise LookupError(f"Пользователь с id={user_id} не найден")

            profile = user.profile

            if profile is None:
                profile = await profile_repo.find_by_id(user_id)

            if profile is None:
                raise LookupError(f"Профиль с id={user_id} не найден")

            collection = await profile_repo.get_collection_stats(user_id)
            season = await profile_repo.get_active_season()

            user_season = None
            position = None

            if season is not None:
                user_season = await profile_repo.get_user_season(
                    user_id, season.id
                )
                position = await profile_repo.get_season_position(
                    user_id, season.id
                )

            request = self._build_request(
                user,
                profile,
                collection,
                season,
                user_season,
                position,
                display_name=user.name,
                avatar=avatar,
            )
            caption = self._build_caption(request)

        image = await self.client.get_profile_picture(request)

        logger.info("Отправлен профиль пользователя: user=%s", user_id)
        return image, caption

    def _build_request(
        self,
        user: User,
        profile: Profile,
        collection: CollectionStats,
        season: Season | None,
        user_season: UserSeason | None,
        position: int | None,
        *,
        display_name: str | None = None,
        avatar: Path | str | None = None,
    ) -> ProfileClientRequest:
        now = datetime.now(timezone.utc)

        username = display_name or user.name
        usertitle = profile.title.name if profile.title else "—"

        vip = (
            user.vip is not None
            and self._as_aware(user.vip.start_date) <= now
            <= self._as_aware(user.vip.end_date)
        )

        background = profile.background.image_path if profile.background else None

        total = collection.total_cards
        percentage = (collection.owned_unique / total * 100) if total else 0.0

        days_in_game = max((now - self._as_aware(profile.joined)).days, 0)

        clan = user.clan.name if user.clan else "Без клана"

        season_title = season.name if season else "Межсезонье"

        if position is not None:
            season_top = f"#{position}"
        elif season is None:
            season_top = "—"
        else:
            season_top = "Вне топа"

        wins = (
            user_season.wins
            if user_season is not None
            else user.wins
        )

        return ProfileClientRequest(
            username=username,
            usertitle=usertitle,
            vip=vip,
            **({"avatar": avatar} if avatar else {}),
            **({"background": background} if background else {}),
            season_title=season_title,
            common_stats=CommonStats(
                balance=str(user.balance),
                collection_percentage=f"{percentage:.1f}%",
                collection_value=str(collection.total_value),
                shiny=str(collection.shiny_count),
                playtime=f"{days_in_game} дн.",
            ),
            season_stats=SeasonStats(
                clan=clan,
                season_top=season_top,
                win_loss=f"{wins} побед",
            ),
        )

    def _build_caption(self, request: ProfileClientRequest) -> str:
        common = request.common_stats
        season = request.season_stats

        vip_line = "\n⭐ VIP активен" if request.vip else ""

        return (
            f"👤 <b>{request.username}</b>\n"
            f"{request.usertitle}{vip_line}\n"
            f"\n"
            f"💰 Баланс: <b>{common.balance}</b> ¥\n"
            f"🃏 Коллекция: <b>{common.collection_percentage}</b>\n"
            f"💎 Ценность коллекции: <b>{common.collection_value}</b> ¥\n"
            f"✨ Шайни: <b>{common.shiny}</b>\n"
            f"⏳ В игре: <b>{common.playtime}</b>\n"
            f"\n"
            f"🏰 Сезон: <b>{request.season_title}</b>\n"
            f"🛡 Клан: <b>{season.clan}</b>\n"
            f"🏆 Место в топе: <b>{season.season_top}</b>\n"
            f"⚔ Победы: <b>{season.win_loss}</b>"
        )

    @staticmethod
    def _as_aware(value: datetime) -> datetime:
        """Привести naive-дату (SQLite) к UTC-aware для сравнений."""
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
