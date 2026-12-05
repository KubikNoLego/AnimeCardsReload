from typing import Literal

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload, selectinload

from animecards.database.models import Banner, BannerCard, BannerPity
from animecards.database.models.cards import Card, Verse
from animecards.database.models.types import CardType
from animecards.database.repositories import BannerPityRepository, BannerRepository

from .abstract import Service


class BannerService(Service):
    STANDARD_BANNER_ID = 1

    async def find_by_id(self, banner_id: int) -> Banner | None:
        async with self.session() as session:
            return await BannerRepository(session).find_by_id(banner_id)

    async def find_pity(self, user_id: int, banner_id: int) -> BannerPity | None:
        async with self.session() as session:
            return await BannerPityRepository(session).find_pity(user_id, banner_id)

    async def get_or_create_pity(
        self, user_id: int, banner_id: int
    ) -> BannerPity:
        async with self.session() as session:
            return await BannerPityRepository(session).get_or_create(
                user_id, banner_id
            )

    async def increment_pity(
        self,
        user_id: int,
        banner_id: int,
        field: Literal["ssr", "sr", "s"],
    ) -> BannerPity:
        async with self.session() as session:
            return await BannerPityRepository(session).increment(
                user_id, banner_id, field
            )

    async def reset_pity(self, user_id: int, banner_id: int) -> BannerPity:
        async with self.session() as session:
            return await BannerPityRepository(session).reset(user_id, banner_id)

    async def get_card_pool(
        self, banner: Banner, *, session: AsyncSession | None = None
    ) -> list[Card]:
        if session is not None:
            return await self._get_card_pool(session, banner)

        async with self.session() as session:
            return await self._get_card_pool(session, banner)

    async def _get_card_pool(
        self, session: AsyncSession, banner: Banner
    ) -> list[Card]:
        if banner.id != self.STANDARD_BANNER_ID:
            stmt = (
                select(Card)
                .outerjoin(BannerCard, BannerCard.card_id == Card.id)
                .where(
                    or_(
                        BannerCard.banner_id == banner.id,
                        and_(
                            Card.card_type == CardType.STANDARD,
                            Card.verse_id == banner.verse_id,
                        ),
                    )
                )
                .options(
                    lazyload("*"),
                    selectinload(Card.verse),
                    selectinload(Card.rarity),
                )
            )
            result = await session.execute(stmt)
            cards = list(result.scalars().all())
            if not cards:
                raise LookupError(f"В баннере id={banner.id} нет карт")
            return cards

        daily_verse = await session.scalar(
            select(Verse).where(Verse.daily.is_(True))
        )
        if daily_verse is None:
            raise LookupError(
                "Отсутствует ежедневная вселенная для стандартного баннера"
            )

        result = await session.scalars(
            select(Card).where(
                Card.verse_id == daily_verse.id,
                Card.card_type == CardType.STANDARD,
            ).options(
                lazyload("*"),
                selectinload(Card.verse),
                selectinload(Card.rarity),
            )
        )
        cards = list(result)
        if not cards:
            raise LookupError(
                "В ежедневной вселенной нет карт стандартного типа"
            )
        return cards

    async def find_by_verse(self, verse_id: int) -> list[Banner]:
        async with self.session() as session:
            return await BannerRepository(session).find_by_verse(verse_id)

    async def create_banner(
        self,
        name: str,
        image: str | None = None,
        verse_id: int | None = None,
    ) -> Banner:
        async with self.session() as session:
            return await BannerRepository(session).create_banner(
                name=name,
                image=image,
                verse_id=verse_id,
            )

    async def add_card(self, banner_id: int, card_id: int) -> BannerCard:
        async with self.session() as session:
            return await BannerRepository(session).add_card(banner_id, card_id)

    async def remove_card(self, banner_id: int, card_id: int) -> None:
        async with self.session() as session:
            await BannerRepository(session).remove_card(banner_id, card_id)
