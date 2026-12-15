import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.backend.exceptions import (
    InsufficientFundsError,
    ItemAlreadyPurchasedError,
    PriceChangedError,
    ShopItemNotFoundError,
)
from animecards.backend.services.shopservice import ShopService
from animecards.database.models import Base, Item, ItemUseType, User, UserItem


@pytest.mark.asyncio
async def test_shop_purchase_charges_balance_and_is_limited_per_utc_day(
    tmp_path,
) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'shop.db'}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add(User(id=1, name="Player", balance=100))
            session.add(
                Item(
                    id=1,
                    code="ticket",
                    name="Ticket",
                    price=40,
                    use_type=ItemUseType.INSTANT,
                )
            )

        service = ShopService(sessionmaker)
        offers = await service.get_daily_items(user_id=1)
        assert [(item.code, purchased) for item, purchased in offers] == [
            ("ticket", False)
        ]

        result = await service.add_item("ticket", user_id=1)
        assert result == "Покупка успешна: Ticket"
        with pytest.raises(ItemAlreadyPurchasedError, match="уже был куплен"):
            await service.add_item("ticket", user_id=1)
        with pytest.raises(ShopItemNotFoundError):
            await service.add_item("unknown", user_id=1)
        offers = await service.get_daily_items(user_id=1)
        assert [(item.code, purchased) for item, purchased in offers] == [
            ("ticket", True)
        ]

        async with sessionmaker() as session:
            user = await session.get(User, 1)
            inventory = await session.scalar(select(UserItem))
            assert user is not None and user.balance == 60
            assert inventory is not None and inventory.amount == 1
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_shop_purchase_rejects_price_not_matching_catalog_price(
    tmp_path,
) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'shop_price.db'}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add(User(id=1, name="Player", balance=100))
            session.add(
                Item(
                    id=1,
                    code="ticket",
                    name="Ticket",
                    price=40,
                    use_type=ItemUseType.INSTANT,
                )
            )

        with pytest.raises(PriceChangedError, match="Цена предмета изменилась"):
            await ShopService(sessionmaker).add_item("ticket", user_id=1, price=1)

        async with sessionmaker() as session:
            user = await session.get(User, 1)
            inventory = await session.scalar(select(UserItem))
            assert user is not None and user.balance == 100
            assert inventory is None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_shop_purchase_rejects_insufficient_balance_without_changes(
    tmp_path,
) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'shop_insufficient.db'}"
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add(User(id=1, name="Player", balance=10))
            session.add(
                Item(
                    id=1,
                    code="ticket",
                    name="Ticket",
                    price=40,
                    use_type=ItemUseType.INSTANT,
                )
            )

        with pytest.raises(InsufficientFundsError):
            await ShopService(sessionmaker).add_item("ticket", user_id=1)

        async with sessionmaker() as session:
            user = await session.get(User, 1)
            inventory = await session.scalar(select(UserItem))
            assert user is not None and user.balance == 10
            assert inventory is None
    finally:
        await engine.dispose()


def test_shop_timer_has_expected_hour_minute_format() -> None:
    remaining = ShopService.get_time_until_next_update()

    hours, minutes = remaining.split(" часов ")
    assert 0 <= int(hours) <= 23
    assert 0 <= int(minutes.removesuffix(" минут")) <= 59
