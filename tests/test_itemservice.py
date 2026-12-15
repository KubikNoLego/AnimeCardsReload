import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.backend.exceptions import ItemNotFoundError
from animecards.backend.services.itemservice import ItemService
from animecards.database.models import Item, ItemUseType, User, UserItem


@pytest.mark.asyncio
async def test_item_service_inventory_operations(tmp_path) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'items.db'}")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(User.__table__.create)
            await connection.run_sync(Item.__table__.create)
            await connection.run_sync(UserItem.__table__.create)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add_all(
                [
                    User(id=1, name="Player"),
                    Item(
                        id=1,
                        code="luck",
                        name="Luck boost",
                        use_type=ItemUseType.ACTIVE,
                    ),
                ]
            )

        service = ItemService(sessionmaker)

        assert await service.get_amount("luck", 1) == 0
        await service.add(1, "luck", 2)
        assert await service.has_item("luck", 1, amount=2)

        await service.activate(1, "luck")
        assert await service.is_active(1, "luck")

        await service.deactivate(1, "luck")
        assert not await service.is_active(1, "luck")
        assert await service.get_amount("luck", 1) == 1

        await service.remove(1, "luck")
        assert await service.get_amount("luck", 1) == 0

        with pytest.raises(ItemNotFoundError, match="не существует"):
            await service.add(1, "missing")

        with pytest.raises(ValueError, match="Количество"):
            await service.remove(1, "luck", -1)

        async with sessionmaker() as session:
            inventory = await session.scalar(select(UserItem))
            assert inventory is not None and inventory.amount == 0
    finally:
        await engine.dispose()
