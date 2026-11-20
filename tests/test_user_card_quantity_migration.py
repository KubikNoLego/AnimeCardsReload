import sys
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.rename_user_card_level import rename_user_card_level


@pytest.mark.asyncio
async def test_rename_user_card_level_migration(tmp_path) -> None:
    database_url = f"sqlite:///{tmp_path / 'legacy.db'}"
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "CREATE TABLE user_cards "
                    "(id INTEGER PRIMARY KEY, level INTEGER NOT NULL)"
                )
            )
            await connection.execute(
                text("INSERT INTO user_cards (id, level) VALUES (1, 7)")
            )
    finally:
        await engine.dispose()

    assert await rename_user_card_level(database_url)

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    try:
        async with engine.connect() as connection:
            columns = await connection.run_sync(
                lambda sync_connection: {
                    column["name"]
                    for column in inspect(sync_connection).get_columns(
                        "user_cards"
                    )
                }
            )
            quantity = await connection.scalar(
                text("SELECT quantity FROM user_cards WHERE id = 1")
            )
        assert "quantity" in columns
        assert "level" not in columns
        assert quantity == 7
    finally:
        await engine.dispose()
