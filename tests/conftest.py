"""Общие фикстуры и хелперы для тестов PvP-системы."""

from datetime import date, timedelta

import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from animecards.database.models import (
    Banner,
    Base,
    Card,
    Rarity,
    Season,
    User,
    UserCard,
    Verse,
)
from animecards.database.models.types import CardType


@pytest.fixture
async def pvp_engine(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'pvp.db'}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def sessionmaker(pvp_engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(pvp_engine, expire_on_commit=False)


@pytest.fixture
async def base_data(sessionmaker):
    """Базовые данные: редкости, вселенная, баннер, сезоны и игроки."""
    today = date.today()

    async with sessionmaker.begin() as session:
        for rarity_id in range(1, 6):
            session.add(
                Rarity(
                    id=rarity_id,
                    name=f"R{rarity_id}",
                    drop_rate=100,
                    luck_multiplier=1.0,
                    value=0,
                )
            )

        session.add(Verse(id=1, name="TestVerse", daily=False))
        session.add(Banner(id=1, name="TestBanner", verse_id=1))

        session.add_all(
            [
                Season(
                    id=1,
                    name="Активный сезон",
                    banner_id=1,
                    started_at=today - timedelta(days=1),
                    ended_at=today + timedelta(days=1),
                ),
                Season(
                    id=2,
                    name="Будущий сезон",
                    banner_id=1,
                    started_at=today + timedelta(days=2),
                    ended_at=today + timedelta(days=3),
                ),
            ]
        )

        session.add_all(
            [
                User(id=1, name="Alice"),
                User(id=2, name="Bob"),
                User(id=3, name="Carol"),
            ]
        )

    return {"season_id": 1, "other_season_id": 2}


async def create_card(
    session: AsyncSession,
    *,
    card_id: int,
    user_id: int,
    rarity_id: int,
    value: int,
    card_type: CardType = CardType.SEASONAL,
    name: str | None = None,
) -> UserCard:
    """Создаёт карту и экземпляр в инвентаре пользователя."""
    card = Card(
        id=card_id,
        name=name or f"card-{card_id}",
        value=value,
        card_type=card_type,
        verse_id=1,
        rarity_id=rarity_id,
        icon="icon.webp",
        shiny_icon=None,
        droppable=True,
    )
    session.add(card)

    usercard = UserCard(
        user_id=user_id,
        card_id=card_id,
        quantity=1,
        shiny=False,
    )
    session.add(usercard)

    await session.flush()
    return usercard
