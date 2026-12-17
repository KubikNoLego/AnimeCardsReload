from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.database.models import Background, Base, Profile, User
from animecards.database.models.titles import Title
from animecards.schemas.titles import TitleBuffs


@pytest.mark.asyncio
async def test_profile_new_fields_have_safe_defaults(tmp_path) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'profile.db'}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add(User(id=1, name="Player"))
            session.add(Profile(id=1, joined=datetime.now(UTC)))
            session.add(Background(code="gold", name="Gold"))

        async with sessionmaker.begin() as session:
            profile = await session.get(Profile, 1)
            assert profile is not None
            assert profile.is_public is True
            assert profile.status is None
            assert profile.background is None
            assert profile.favorite_card_id is None

            profile.status = "Коллекционирую шайни"
            profile.background = await session.get(Background, 1)

        async with sessionmaker() as session:
            profile = await session.get(Profile, 1)
            assert profile is not None
            assert profile.status == "Коллекционирую шайни"
            assert profile.background is not None
            assert profile.background.code == "gold"
    finally:
        await engine.dispose()


def test_title_shiny_boost_returns_its_own_buff() -> None:
    buffs = TitleBuffs(shiny_boost=0.25)
    title = Title(title="Шайни-хантер", buffs=buffs, rarity_id=1)

    assert title.shiny_boost == 0.25
    assert title.luck_boost == 0.0
