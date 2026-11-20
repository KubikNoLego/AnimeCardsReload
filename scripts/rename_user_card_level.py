#!/usr/bin/env python3
"""Rename the user_cards.level column to quantity."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def rename_user_card_level(database_url: str) -> bool:
    engine = create_async_engine(_async_database_url(database_url))
    try:
        async with engine.begin() as connection:
            if "user_cards" not in await connection.run_sync(
                lambda sync_connection: inspect(sync_connection).get_table_names()
            ):
                return False

            columns = await connection.run_sync(
                lambda sync_connection: {
                    column["name"]
                    for column in inspect(sync_connection).get_columns(
                        "user_cards"
                    )
                }
            )
            has_old_name = "level" in columns
            has_new_name = "quantity" in columns
            if has_old_name and has_new_name:
                raise ValueError(
                    "Both user_cards.level and user_cards.quantity exist"
                )
            if not has_old_name:
                return False

            await connection.execute(
                text(
                    'ALTER TABLE "user_cards" '
                    'RENAME COLUMN "level" TO "quantity"'
                )
            )
            return True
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

    renamed = await rename_user_card_level(database_url)
    if renamed:
        print("Renamed user_cards.level to user_cards.quantity.")
    else:
        print("No legacy user_cards.level column found; no changes made.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
