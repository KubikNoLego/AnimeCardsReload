import logging
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import lazyload, selectinload

from animecards.backend.exceptions import (
    BannerNotFoundError,
    InsufficientFundsError,
    InvalidOpenAmountError,
    StandardBannerCooldownError,
    StandardBannerLimitError,
    UserNotFound,
)
from animecards.backend.services.abstract import Service
from animecards.backend.services.bannerservice import BannerService
from animecards.backend.services.buffsservice import BuffsService
from animecards.backend.services.rarityservice import RarityService
from animecards.backend.services.referralservice import ReferralService
from animecards.backend.services.userservice import UserService
from animecards.backend.settings import Settings
from animecards.database.models.banners import Banner, BannerPity
from animecards.database.models.titles import Title
from animecards.database.models.users import User
from animecards.database.repositories import TitleRepository, UserTitleRepository

from .config import GACHA_CONFIG, GachaConfig
from .draw import GachaDrawService
from .history import GachaHistoryService
from .results import GachaRewardResult
from .reward import GachaRewardService

logger = logging.getLogger(__name__)


class GachaService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        config: GachaConfig = GACHA_CONFIG,
    ) -> None:
        super().__init__(sessionmaker)

        self.config = config

        self.draw_service = GachaDrawService(config)

        self.banner_service = BannerService(sessionmaker)
        self.buffs_service = BuffsService(sessionmaker)
        self.rarity_service = RarityService(sessionmaker)
        self.history_service = GachaHistoryService(sessionmaker)
        self.reward_service = GachaRewardService(config)
        self.referral_service = ReferralService(
            sessionmaker,
            UserService(sessionmaker),
        )

    async def check_req(
        self,
        banner_id: int,
        user_id: int,
        amount: int = 1,
    ) -> bool:
        if amount < 1:
            return False

        async with self.session() as session:
            user = await session.scalar(
                select(User)
                .where(User.id == user_id)
                .options(lazyload("*"), selectinload(User.vip))
            )

            banner = await session.scalar(
                select(Banner).where(Banner.id == banner_id).options(lazyload("*"))
            )

            if user is None or banner is None:
                return False

            if banner_id == self.config.standard_banner_id:
                if amount != 1:
                    return False

                if user.next_open_at is None:
                    return True

                return self._as_utc(user.next_open_at) <= datetime.now(UTC)

            required = self._open_cost(user, amount)
            return user.balance >= required

    async def open_banner(
        self,
        banner_id: int,
        user_id: int,
        amount: int = 1,
    ) -> GachaRewardResult:
        if amount < 1:
            raise InvalidOpenAmountError(amount)

        async with self.session() as session:
            user = await self._get_user(session, user_id)

            now = datetime.now(UTC)

            await self._charge(
                user=user,
                banner_id=banner_id,
                amount=amount,
                now=now,
            )

            banner = await self._get_banner(session, banner_id)

            rarities = await self.rarity_service.get_rarities(session=session)

            if not rarities:
                raise LookupError("Не настроены редкости")

            pity = await self._get_pity(
                session=session,
                user_id=user_id,
                banner_id=banner_id,
            )

            pool = await self.banner_service.get_card_pool(
                banner,
                session=session,
            )

            buffs = await self.buffs_service.get_buffs(
                user_id,
                session=session,
            )

            # Здесь происходит собственно выпадение.
            selected_cards = self.draw_service.draw(
                pool=pool,
                rarities=rarities,
                pity=pity,
                buffs=buffs,
                amount=amount,
            )

            # Выдача карт, обработка копий, shiny и валюты.
            display_cards = await self.reward_service.grant_cards(
                session=session, cards=selected_cards, user_id=user_id
            )

            # Йены возвращаются только на стандартном баннере; открытие
            # сезонного — чистая трата (grant_yens пропускает сезонные).
            base_yen, buff_yen = await self.reward_service.grant_yens(
                buffs=buffs,
                user=user,
                cards=display_cards,
                is_seasonal=banner_id != self.config.standard_banner_id,
            )

            # История получает уже итоговые карты для отображения.
            await self.history_service.record_openings(
                user_id=user_id,
                banner_id=banner_id,
                cards=display_cards,
                session=session,
            )

            # Реферальная цель приглашённого проверяется в той же
            # транзакции, что и выдача карт.
            referral_reward = await self.referral_service.check_referral_progress(
                session=session,
                user_id=user_id,
            )

            result = GachaRewardResult(
                base_yens=base_yen,
                buff_yens=buff_yen,
                cards=display_cards,
                referral_reward=referral_reward,
            )

            logger.info(
                "Баннер открыт: user=%s banner=%s cards=%s",
                user_id,
                banner_id,
                len(display_cards),
            )

            return result

    async def open_title(self, user_id: int) -> tuple[Title, bool]:
        async with self.session() as session:
            user = await self._get_user(session, user_id)

            if user.balance < self.config.title_open_cost:
                raise InsufficientFundsError(
                    required=self.config.title_open_cost,
                    available=user.balance,
                )

            rarities = await self.rarity_service.get_rarities(session=session)

            if not rarities:
                raise LookupError("Не настроены редкости")

            buffs = await self.buffs_service.get_buffs(user_id, session=session)

            rarity = self.draw_service.select_rarity(
                {rarity.id: rarity for rarity in rarities},
                BannerPity(user_id=0, banner_id=0, ssr=85, sr=0, s=0),
                buffs,
            )

            titles = await TitleRepository(session).find_by_rarity(rarity.id)
            droppable = [title for title in titles if title.droppable]

            if not droppable:
                logger.error(
                    "Нет доступных для дропа титулов с редкостью id=%s",
                    rarity.id,
                )
                raise LookupError(f"Нет доступных титулов с редкостью {rarity.name}")

            title = random.choice(droppable)
            granted = await UserTitleRepository(session).grant_title(user_id, title.id)

            user.balance -= self.config.title_open_cost

            logger.info(
                "Титул открыт: user=%s title=%s rarity=%s",
                user_id,
                title.id,
                rarity.id,
            )
            return title, granted is not None

    async def _get_user(
        self,
        session: AsyncSession,
        user_id: int,
    ) -> User:
        user = await session.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .options(lazyload("*"), selectinload(User.vip))
        )

        if user is None:
            raise UserNotFound(user_id)

        return user

    async def _get_banner(
        self,
        session: AsyncSession,
        banner_id: int,
    ) -> Banner:
        banner = await session.scalar(
            select(Banner).where(Banner.id == banner_id).options(lazyload("*"))
        )

        if banner is None:
            raise BannerNotFoundError(banner_id)

        return banner

    async def _get_pity(
        self,
        session: AsyncSession,
        user_id: int,
        banner_id: int,
    ) -> BannerPity:
        pity = await session.scalar(
            select(BannerPity).where(
                BannerPity.user_id == user_id,
                BannerPity.banner_id == banner_id,
            )
        )

        if pity is None:
            pity = BannerPity(
                user_id=user_id,
                banner_id=banner_id,
            )
            session.add(pity)
            await session.flush()

        return pity

    async def _charge(
        self,
        user: User,
        banner_id: int,
        amount: int,
        now: datetime,
    ) -> None:
        if banner_id == self.config.standard_banner_id:
            if amount != 1:
                raise StandardBannerLimitError(amount)

            if user.next_open_at is not None and self._as_utc(user.next_open_at) > now:
                raise StandardBannerCooldownError()

            user.next_open_at = now + self._standard_cooldown(now)
            return

        required = self._open_cost(user, amount)

        if user.balance < required:
            raise InsufficientFundsError(
                required=required,
                available=user.balance,
            )

        user.balance -= required

    def _open_cost(self, user: User, amount: int) -> int:
        """Стоимость открытий с учётом VIP-скидки на сезонные баннеры."""
        cost = self.config.open_cost
        if user.vip:
            cost = int(cost * (1 - Settings.vip.seasonal_banner_discount))
        return cost * amount

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)

        return value.astimezone(UTC)

    @staticmethod
    def _standard_cooldown(now: datetime) -> timedelta:
        return timedelta(hours=2 if now.weekday() >= 5 else 3)
