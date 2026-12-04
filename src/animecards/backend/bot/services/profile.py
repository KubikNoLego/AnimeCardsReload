from datetime import datetime, timezone
from html import escape as html_escape
from pathlib import Path

from httpx import ConnectError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.bot.clients.profileclient import ProfileServiceClient
from animecards.backend.bot.messages.profile import PROFILE
from animecards.backend.bot.models.profile import (
    CommonStats,
    DEFAULT_AVATAR,
    ProfileClientRequest,
    SeasonStats,
)
from animecards.backend.expections import UserNotFound
from animecards.database.models import Profile, Season, User, UserSeason
from animecards.database.repositories import (
    CollectionStats,
    ProfileRepository,
    UserRepository,
)

from animecards.backend.services.abstract import Service


class ProfileImageService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
    ) -> None:
        super().__init__(sessionmaker)
        self.client = ProfileServiceClient()

    async def get_profile_card(
        self,
        user_id: int,
        *,
        avatar: Path | str | None = None,
    ) -> tuple[bytes | None, str]:
        async with self.session() as session:
            user = await UserRepository(session).find_by_id(user_id)
            if user is None:
                raise UserNotFound(user_id)

            profile_repo = ProfileRepository(session)
            profile = user.profile or await profile_repo.find_by_id(user_id)
            if profile is None:
                raise LookupError(f"Профиль с id={user_id} не найден")

            collection = await profile_repo.get_collection_stats(user_id)
            season = await profile_repo.get_active_season()
            user_season = (
                await profile_repo.get_user_season(user_id, season.id)
                if season is not None
                else None
            )
            position = (
                await profile_repo.get_season_position(user_id, season.id)
                if season is not None
                else None
            )
            request = self._build_request(
                user, profile, collection, season, user_season, position, avatar
            )

        try:
            image = await self.client.get_profile_picture(request)
        except ConnectError:
            image = None

        return image, self._build_caption(request)

    def _build_request(
        self,
        user: User,
        profile: Profile,
        collection: CollectionStats,
        season: Season | None,
        user_season: UserSeason | None,
        position: int | None,
        avatar: Path | str | None,
    ) -> ProfileClientRequest:
        now = datetime.now(timezone.utc)
        vip_active = (
            user.vip is not None
            and self._as_aware(user.vip.start_date) <= now
            <= self._as_aware(user.vip.end_date)
        )

        total = collection.total_cards
        percentage = (collection.owned_unique / total * 100) if total else 0.0
        days_in_game = max((now - self._as_aware(profile.joined)).days, 0)
        if position is not None:
            season_top = f"#{position}"
        elif season is None:
            season_top = "—"
        else:
            season_top = "Вне топа"

        return ProfileClientRequest(
            id=str(user.id),
            avatar=avatar or DEFAULT_AVATAR,
            username=user.name,
            usertitle=profile.title.name if profile.title else "—",
            vip=vip_active,
            season_title=season.name if season else "Межсезонье",
            common_stats=CommonStats(
                balance=str(user.balance),
                collection_percentage=f"{percentage:.1f}%",
                collection_value=str(collection.total_value),
                shiny=str(collection.shiny_count),
                playtime=f"{days_in_game} дн.",
            ),
            season_stats=SeasonStats(
                clan=user.clan.name if user.clan else "Без клана",
                season_top=season_top,
                win_loss=f"{user_season.wins if user_season else user.wins} побед",
            ),
        )

    def _build_caption(self, request: ProfileClientRequest) -> str:
        common = request.common_stats
        season = request.season_stats

        vip_line = "\n⭐ VIP" if request.vip else ""

        return PROFILE.format(
            username = html_escape(request.username),
            usertitle = html_escape(request.usertitle),
            vip_line = vip_line,
            id = html_escape(request.id),
            balance = html_escape(common.balance),
            collection_percentage = html_escape(common.collection_percentage),
            collection_value = html_escape(common.collection_value),
            shiny = html_escape(common.shiny),
            playtime = html_escape(common.playtime),
            season_title = html_escape(request.season_title),
            clan = html_escape(season.clan),
            season_top = html_escape(season.season_top),
            win_loss = html_escape(season.win_loss)
        )

    @staticmethod
    def _as_aware(value: datetime) -> datetime:
        """Привести naive-дату (SQLite) к UTC-aware для сравнений."""
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
