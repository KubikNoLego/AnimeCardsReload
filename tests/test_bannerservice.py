import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.backend.services.bannerservice import BannerService
from animecards.database.models import (
    Base,
    Banner,
    BannerCard,
    Card,
    Rarity,
    Verse,
)


@pytest.mark.parametrize("banner_id", [1, 2])
@pytest.mark.asyncio
async def test_card_pool_relationships_remain_available_after_session_closes(
    tmp_path, banner_id: int
) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'banners.db'}"
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add_all(
                [
                    Verse(id=1, name="Test verse", daily=True),
                    Rarity(id=1, name="SSR", value=100),
                    Banner(id=banner_id, name="Test banner", verse_id=1),
                    Card(
                        id=1,
                        name="Test card",
                        verse_id=1,
                        rarity_id=1,
                        icon="card.png",
                        shiny_icon=None,
                        droppable=True,
                    ),
                    BannerCard(banner_id=banner_id, card_id=1),
                ]
            )

        cards = await BannerService(sessionmaker).get_card_pool(
            Banner(id=banner_id, name="Test banner", verse_id=1)
        )

        assert cards[0].icon_path().endswith("/Test verse/card.png")
        assert cards[0].rarity.name == "SSR"
    finally:
        await engine.dispose()
