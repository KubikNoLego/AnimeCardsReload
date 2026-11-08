#!/usr/bin/env python3
"""Rename legacy database tables to the current model naming convention."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

TABLE_RENAMES = {
    "user_season": "user_seasons",
    "usercards": "user_cards",
    "usertitles": "user_titles",
    "promocodes": "promo_codes",
    "bannerpities": "banner_pities",
    "useritems": "user_items",
}


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def rename_model_tables(database_url: str) -> list[tuple[str, str]]:
    engine = create_async_engine(_async_database_url(database_url))
    try:
        async with engine.begin() as connection:
            table_names = await connection.run_sync(
                lambda sync_connection: set(inspect(sync_connection).get_table_names())
            )
            pending_renames = [
                (old_name, new_name)
                for old_name, new_name in TABLE_RENAMES.items()
                if old_name in table_names
            ]
            conflicts = [
                (old_name, new_name)
                for old_name, new_name in pending_renames
                if new_name in table_names
            ]
            if conflicts:
                details = ", ".join(
                    f"{old_name} and {new_name}" for old_name, new_name in conflicts
                )
                raise ValueError(f"Both legacy and renamed tables exist: {details}")

            for old_name, new_name in pending_renames:
                await connection.execute(
                    text(f'ALTER TABLE "{old_name}" RENAME TO "{new_name}"')
                )
            return pending_renames
    finally:
        await engine.dispose()


async def _run(args: argparse.Namespace) -> None:
    database_url = (
        args.database_url
        or os.environ.get("MIGRATION_DATABASE_URL")
        or os.environ.get("DB_URL")
    )
    if not database_url:
        raise ValueError(
            "Set MIGRATION_DATABASE_URL or DB_URL, or pass --database-url"
        )

    renamed = await rename_model_tables(database_url)
    if renamed:
        print("Renamed tables: " + ", ".join(f"{old} -> {new}" for old, new in renamed))
    else:
        print("No legacy model tables found; no changes made.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
