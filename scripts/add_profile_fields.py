"""Add the profile presentation columns to an existing database."""

from __future__ import annotations

import argparse
import asyncio
import os

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

# Фоны вынесены в отдельный каталог; см. migrate_profile_backgrounds.py.
PROFILE_COLUMNS = {
    "status": "VARCHAR(120)",
    "favorite_card_id": "INTEGER REFERENCES user_cards(id) ON DELETE SET NULL",
    "is_public": "BOOLEAN NOT NULL DEFAULT TRUE",
}


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def add_profile_fields(database_url: str) -> list[str]:
    engine = create_async_engine(_async_database_url(database_url))
    try:
        async with engine.begin() as connection:
            table_names = await connection.run_sync(
                lambda sync_connection: set(inspect(sync_connection).get_table_names())
            )
            if "profiles" not in table_names:
                return []

            columns = await connection.run_sync(
                lambda sync_connection: {
                    column["name"]
                    for column in inspect(sync_connection).get_columns("profiles")
                }
            )
            missing = [name for name in PROFILE_COLUMNS if name not in columns]
            for name in missing:
                await connection.execute(
                    text(
                        f'ALTER TABLE "profiles" ADD COLUMN "{name}" '
                        f"{PROFILE_COLUMNS[name]}"
                    )
                )
            return missing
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

    added = await add_profile_fields(database_url)
    if added:
        print("Added profiles columns: " + ", ".join(added))
    else:
        print("No profile columns missing; no changes made.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
