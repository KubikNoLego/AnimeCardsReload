from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.backend.services.buffsservice import BuffsService
from animecards.database.models import (
    Base,
    Item,
    ItemUseType,
    Profile,
    User,
    UserItem,
)


@pytest.mark.asyncio
async def test_active_item_buffs_are_added_to_user_buffs(tmp_path) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'buffs.db'}"
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add(User(id=1, name="Player"))
            session.add(Profile(id=1, joined=datetime.now()))
            session.add_all(
                [
                    Item(
                        id=item_id,
                        code=code,
                        name=code,
                        use_type=ItemUseType.ACTIVE,
                    )
                    for item_id, code in (
                        (2, "luck_bonus"),
                        (3, "yen_bonus"),
                        (5, "duplicator"),
                    )
                ]
            )
            session.add_all(
                [
                    UserItem(user_id=1, item_id=item_id, amount=1, active=True)
                    for item_id in (2, 3, 5)
                ]
            )

        buffs = await BuffsService(sessionmaker).get_buffs(user_id=1, session=session)

        assert buffs.luck == 1.3
        assert buffs.yen == 1.4
        assert buffs.duplicator is True
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_inactive_item_buffs_are_not_applied(tmp_path) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'inactive_buffs.db'}"
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        async with sessionmaker.begin() as session:
            session.add(User(id=1, name="Player"))
            session.add(Profile(id=1, joined=datetime.now()))
            session.add(
                Item(
                    id=2,
                    code="luck_bonus",
                    name="Luck bonus",
                    use_type=ItemUseType.ACTIVE,
                )
            )
            session.add(
                UserItem(user_id=1, item_id=2, amount=1, active=False)
            )

        buffs = await BuffsService(sessionmaker).get_buffs(user_id=1, session=session)

        assert buffs.luck == 1.0
    finally:
        await engine.dispose()
