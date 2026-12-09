import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.backend.bot.models.pagination import (
    ItemState,
    TitleState,
    UserCardState,
)
from animecards.backend.services.inventoryservice import InventoryService
from animecards.database.models import (
    Base,
    Card,
    Item,
    ItemUseType,
    Rarity,
    Title,
    User,
    UserCard,
    UserItem,
    UserTitle,
    Verse,
)
from animecards.schemas.titles import TitleBuffs


@pytest.mark.asyncio
async def test_inventory_service_counts_and_paginates_each_inventory(
    tmp_path,
) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'inventory.db'}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add_all(
                [
                    User(id=1, name="Player"),
                    Rarity(id=1, name="Common"),
                    Verse(id=1, name="Anime"),
                    Item(
                        id=1,
                        code="ticket",
                        name="Ticket",
                        use_type=ItemUseType.INSTANT,
                    ),
                    Item(
                        id=2,
                        code="chest",
                        name="Chest",
                        use_type=ItemUseType.INSTANT,
                    ),
                    Item(
                        id=3,
                        code="empty",
                        name="Empty",
                        use_type=ItemUseType.INSTANT,
                    ),
                ]
            )
            await session.flush()
            session.add_all(
                [
                    Card(
                        id=1,
                        name="Character",
                        verse_id=1,
                        rarity_id=1,
                        icon="character.png",
                        shiny_icon=None,
                        droppable=True,
                    ),
                    Title(
                        id=1,
                        title="Collector",
                        buffs=TitleBuffs(),
                        rarity_id=1,
                    ),
                    UserItem(user_id=1, item_id=1, amount=2),
                    UserItem(user_id=1, item_id=2, amount=1),
                    UserItem(user_id=1, item_id=3, amount=0),
                    UserTitle(user_id=1, title_id=1),
                ]
            )
            await session.flush()
            session.add_all(
                [
                    Card(
                        id=2,
                        name="Another Character",
                        verse_id=1,
                        rarity_id=1,
                        icon="character.png",
                        shiny_icon=None,
                        droppable=True,
                    ),
                ]
            )
            session.add_all(
                [
                    UserCard(user_id=1, card_id=1, shiny=False, quantity=5),
                    UserCard(user_id=1, card_id=2, shiny=False, quantity=2),
                ]
            )

        service = InventoryService(sessionmaker)

        cards = UserCardState(per_page=1, sort_by="quantity")
        assert await service.count_user_cards(1, cards) == 2
        first_card_page = await service.get_user_cards(1, cards)
        assert first_card_page[0].quantity == 5
        cards.page = 1
        second_card_page = await service.get_user_cards(1, cards)
        assert len(first_card_page) == len(second_card_page) == 1
        assert first_card_page[0].id != second_card_page[0].id
        assert second_card_page[0].quantity == 2
        assert first_card_page[0].card.name == "Character"

        items = ItemState(per_page=1)
        assert await service.count_user_items(1, items) == 2
        first_item_page = await service.get_user_items(1, items)
        items.page = 1
        second_item_page = await service.get_user_items(1, items)
        assert [first_item_page[0].amount, second_item_page[0].amount] == [2, 1]

        titles = TitleState()
        assert await service.count_user_titles(1, titles) == 1
        title_page = await service.get_user_titles(1, titles)
        assert title_page[0].title.title == "Collector"
        assert title_page[0].title.rarity.name == "Common"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_user_cards_shiny_filter(tmp_path) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'shiny.db'}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add_all(
                [
                    User(id=1, name="Player"),
                    Rarity(id=1, name="Common"),
                    Verse(id=1, name="Anime"),
                ]
            )
            await session.flush()
            session.add_all(
                [
                    Card(
                        id=1,
                        name="Shiny Card",
                        verse_id=1,
                        rarity_id=1,
                        icon="card.png",
                        shiny_icon="shiny.png",
                        droppable=True,
                    ),
                    Card(
                        id=2,
                        name="Regular Card",
                        verse_id=1,
                        rarity_id=1,
                        icon="card.png",
                        shiny_icon=None,
                        droppable=True,
                    ),
                ]
            )
            session.add_all(
                [
                    UserCard(user_id=1, card_id=1, shiny=True, quantity=1),
                    UserCard(user_id=1, card_id=2, shiny=False, quantity=1),
                ]
            )

        service = InventoryService(sessionmaker)

        all_state = UserCardState(per_page=10)
        assert await service.count_user_cards(1, all_state) == 2
        assert len(await service.get_user_cards(1, all_state)) == 2

        shiny_state = UserCardState(per_page=10, shiny=True)
        assert await service.count_user_cards(1, shiny_state) == 1

        shiny_cards = await service.get_user_cards(1, shiny_state)
        assert [user_card.card_id for user_card in shiny_cards] == [1]
        assert all(user_card.shiny for user_card in shiny_cards)
    finally:
        await engine.dispose()
