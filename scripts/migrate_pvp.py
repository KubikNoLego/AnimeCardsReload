"""Add the PvP columns/tables to an existing database.

Идемпотентен: добавляет только отсутствующие колонки, таблицы и индексы.
Новые таблицы создаются через ``Base.metadata.create_all`` (только
отсутствующие), существующие таблицы дополняются через ALTER TABLE.
Для SQLite изменение nullable у ``pvp_match_rounds`` выполняется
пересозданием таблицы с переносом данных.
"""

from __future__ import annotations

import argparse
import asyncio
import os

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from animecards.database.models import Base

# Колонки, добавляемые в существующие таблицы: (таблица, колонка, DDL-тип).
ADDED_COLUMNS: dict[str, list[tuple[str, str, str]]] = {
    "cards": [
        (
            "ability_id",
            "INTEGER REFERENCES card_abilities(id) ON DELETE SET NULL",
        ),
    ],
    "seasons": [
        ("finished_at", "DATETIME"),
    ],
    "pvp_queue": [
        ("created_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"),
    ],
    "pvp_matches": [
        ("status", "VARCHAR(19) NOT NULL DEFAULT 'Завершён'"),
    ],
    "pvp_match_rounds": [
        ("winner_player", "INTEGER"),
        # NOT NULL DEFAULT — иначе пересоздание таблицы SQLite
        # скопирует NULL в новую NOT NULL-колонку.
        ("effects", "JSON NOT NULL DEFAULT '{}'"),
        ("rarity_name", "VARCHAR(50) NOT NULL DEFAULT ''"),
    ],
}


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def _add_missing_columns(connection, dialect: str) -> list[str]:
    added: list[str] = []

    for table, columns in ADDED_COLUMNS.items():
        table_names = await connection.run_sync(
            lambda sync_connection: set(inspect(sync_connection).get_table_names())
        )
        if table not in table_names:
            continue

        existing = await connection.run_sync(
            lambda sync_connection, table=table: {
                column["name"] for column in inspect(sync_connection).get_columns(table)
            }
        )

        for name, col_type in columns:
            if name in existing:
                continue
            await connection.execute(
                text(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {col_type}')
            )
            added.append(f"{table}.{name}")

    return added


async def _fix_round_card_nullability(connection, dialect: str) -> bool:
    """Делает снимки карт раунда nullable (пустые слоты)."""
    table_names = await connection.run_sync(
        lambda sync_connection: set(inspect(sync_connection).get_table_names())
    )
    if "pvp_match_rounds" not in table_names:
        return False

    columns = await connection.run_sync(
        lambda sync_connection: {
            column["name"]: column
            for column in inspect(sync_connection).get_columns("pvp_match_rounds")
        }
    )

    nullable_targets = ("player1_card", "player2_card")
    if all(columns[name]["nullable"] for name in nullable_targets if name in columns):
        return False

    if dialect == "postgresql":
        for name in nullable_targets:
            await connection.execute(
                text(
                    f'ALTER TABLE "pvp_match_rounds" '
                    f'ALTER COLUMN "{name}" DROP NOT NULL'
                )
            )
        return True

    # SQLite: пересоздаём таблицу с новой схемой и переносим данные.
    metadata = Base.metadata
    new_table = metadata.tables["pvp_match_rounds"]

    await connection.execute(text("PRAGMA legacy_alter_table=ON"))
    await connection.execute(
        text("ALTER TABLE pvp_match_rounds RENAME TO pvp_match_rounds_old")
    )
    await connection.run_sync(lambda sync_connection: new_table.create(sync_connection))

    # Переносим только колонки, присутствующие в старой таблице.
    old_column_names = await connection.run_sync(
        lambda sync_connection: [
            column["name"]
            for column in inspect(sync_connection).get_columns("pvp_match_rounds_old")
        ]
    )
    common = [name for name in old_column_names if name in new_table.c]
    column_list = ", ".join(f'"{name}"' for name in common)
    await connection.execute(
        text(
            f'INSERT INTO "pvp_match_rounds" ({column_list}) '
            f'SELECT {column_list} FROM "pvp_match_rounds_old"'
        )
    )
    await connection.execute(text("DROP TABLE pvp_match_rounds_old"))
    await connection.execute(text("PRAGMA legacy_alter_table=OFF"))

    return True


async def _create_indexes(connection) -> list[str]:
    created: list[str] = []

    table_names = await connection.run_sync(
        lambda sync_connection: set(inspect(sync_connection).get_table_names())
    )
    if "pvp_queue" not in table_names:
        return created

    existing_indexes = await connection.run_sync(
        lambda sync_connection: {
            index["name"] for index in inspect(sync_connection).get_indexes("pvp_queue")
        }
    )
    if "uq_pvp_queue_active_search" in existing_indexes:
        return created

    await connection.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_pvp_queue_active_search "
            "ON pvp_queue (player1_id) WHERE player2_id IS NULL"
        )
    )
    created.append("uq_pvp_queue_active_search")

    return created


async def migrate_pvp(database_url: str) -> list[str]:
    engine = create_async_engine(_async_database_url(database_url))
    try:
        dialect = engine.dialect.name

        async with engine.begin() as connection:
            # Новые таблицы (card_abilities, season_results и др.) —
            # create_all создаёт только отсутствующие.
            await connection.run_sync(Base.metadata.create_all)

            added = await _add_missing_columns(connection, dialect)
            rebuilt = await _fix_round_card_nullability(connection, dialect)
            indexes = await _create_indexes(connection)

        changes = list(added)
        if rebuilt:
            changes.append("pvp_match_rounds: nullable card snapshots")
        changes.extend(f"index: {name}" for name in indexes)
        return changes
    finally:
        await engine.dispose()


async def _run(args: argparse.Namespace) -> None:
    database_url = (
        args.database_url
        or os.environ.get("MIGRATION_DATABASE_URL")
        or os.environ.get("DB_URL")
    )
    if not database_url:
        raise ValueError("Set MIGRATION_DATABASE_URL or DB_URL, or pass --database-url")

    changes = await migrate_pvp(database_url)
    if changes:
        print("PvP migration changes:\n- " + "\n- ".join(changes))
    else:
        print("PvP schema already up to date; no changes made.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
