from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload

from animecards.backend.services.abstract import Service
from animecards.backend.settings import Settings
from animecards.database.models.items import Item, UserItem
from animecards.database.models.titles import Title
from animecards.database.models.users import Profile, VipSubscription


@dataclass
class UserBuffs:
    luck: float = 1.0
    yen: float = 1.0
    cooldown: float = 0.0
    duplicator: bool = False
    shiny: float = 0.0

    @staticmethod
    def format_percent(value: float) -> str:
        sign = "+" if value >= 0 else "-"
        return f"{sign}{abs(round(value * 100, 3))}%"

    def __str__(self) -> str:
        return "\n".join(
            [
                f"🍀 Бонус на удачу: {self.format_percent(self.luck - 1)}",
                f"👝 Бонус на ¥: {self.format_percent(self.yen - 1)}",
                (
                    f"⌛ Бонус на время открытия: "
                    f"{'+' if self.cooldown <= 0 else '-'}"
                    f"{abs(round(self.cooldown, 3))} мин."
                ),
                f"🎫 Дубликатор: {'✅' if self.duplicator else '❎'}",
                f"✨ Shiny-бонус: {self.format_percent(self.shiny)}",
            ]
        )


class BuffsService(Service):
    async def get_buffs(
        self, user_id: int, *, session: AsyncSession | None = None
    ) -> UserBuffs:
        if session is not None:
            return await self._get_buffs(session, user_id)

        async with self.session() as db_session:
            return await self._get_buffs(db_session, user_id)

    async def _get_buffs(self, session: AsyncSession, user_id: int) -> UserBuffs:
        buffs = UserBuffs()
        result = await session.execute(
            select(Profile.id, Title)
            .outerjoin(Title, Title.id == Profile.title_id)
            .where(Profile.id == user_id)
            .options(lazyload("*"))
        )
        profile = result.one_or_none()
        if profile is None:
            raise LookupError("Нет профиля пользователя")

        active_item_codes = set(
            await session.scalars(
                select(Item.code)
                .join(UserItem, UserItem.item_id == Item.id)
                .where(
                    UserItem.user_id == user_id,
                    UserItem.active.is_(True),
                )
            )
        )
        vip_subscription = await session.scalar(
            select(VipSubscription).where(VipSubscription.user_id == user_id)
        )
        if vip_subscription is not None and vip_subscription.end_date is not None:
            if vip_subscription.end_date.tzinfo is None:
                end_date = vip_subscription.end_date.replace(tzinfo=UTC)
            else:
                end_date = vip_subscription.end_date
            user_vip = end_date > datetime.now(UTC)
        else:
            user_vip = False

        return self.calculate_buffs(buffs, profile[1], active_item_codes, user_vip)

    @staticmethod
    def calculate_buffs(
        buffs: UserBuffs,
        title: Title | None,
        active_item_codes: Collection[str] = frozenset(),
        user_vip: bool | None = None,
    ) -> UserBuffs:
        """Считает общие баффы пользователя (включая VIP-баффы)"""
        if title is not None:
            buffs.luck += title.luck_boost or 0
            buffs.cooldown += title.time_skip or 0
            buffs.yen += title.yen_boost or 0
            buffs.shiny += title.shiny_boost or 0

        if "luck_bonus" in active_item_codes:
            buffs.luck += 0.3
        if "yen_bonus" in active_item_codes:
            buffs.yen += 0.4
        if "duplicator" in active_item_codes:
            buffs.duplicator = True

        if user_vip and Settings.vip is not None:
            vip = Settings.vip
            buffs.luck += vip.luck_bonus
            buffs.yen += vip.yen_bonus_percent
            buffs.cooldown -= vip.standard_banner_time_reduction

        return buffs
