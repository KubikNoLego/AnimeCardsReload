#!/usr/bin/env python3
"""Rename legacy rarity labels and merge Limited into SSR."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from animecards.database.models import Card, Rarity, Title  # noqa: E402

RARITY_RENAMES = {
    1: ("Обычный", "C"),
    2: ("Редкий", "B"),
    3: ("Мифический", "S"),
    4: ("Легендарный", "SR"),
    5: ("Хроно", "SSR"),
    6: ("Лимитированный", "SSR"),
}
SSR_ID = 5
MERGED_RARITY_ID = 6


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def rename_rarities(database_url: str) -> None:
    engine = create_async_engine(_async_database_url(database_url))
    try:
        async with engine.begin() as connection:
            rarities = (
                await connection.execute(
                    select(Rarity.__table__).order_by(Rarity.id)
                )
            ).mappings().all()
            by_id = {rarity["id"]: rarity for rarity in rarities}
            unexpected = set(by_id) - set(RARITY_RENAMES)
            missing = set(RARITY_RENAMES) - set(by_id)
            if unexpected or missing not in (set(), {MERGED_RARITY_ID}):
                raise ValueError(
                    "Expected rarity IDs 1-6 or already-merged IDs 1-5; "
                    f"missing={sorted(missing)}, unexpected={sorted(unexpected)}"
                )

            for rarity_id, (legacy_name, target_name) in RARITY_RENAMES.items():
                if rarity_id not in by_id:
                    continue
                rarity = by_id[rarity_id]
                if rarity["name"] not in {legacy_name, target_name}:
                    raise ValueError(
                        f"Unexpected rarity name for ID {rarity_id}: "
                        f"{rarity['name']!r}"
                    )

            if MERGED_RARITY_ID in by_id:
                ssr = by_id[SSR_ID]
                limited = by_id[MERGED_RARITY_ID]
                await connection.execute(
                    update(Card.__table__)
                    .where(Card.__table__.c.rarity_id == MERGED_RARITY_ID)
                    .values(rarity_id=SSR_ID)
                )
                await connection.execute(
                    update(Title.__table__)
                    .where(Title.__table__.c.rarity_id == MERGED_RARITY_ID)
                    .values(rarity_id=SSR_ID)
                )
                combined_drop_rate = ssr["drop_rate"] + limited["drop_rate"]
                combined_luck_multiplier = (
                    ssr["luck_multiplier"] * ssr["drop_rate"]
                    + limited["luck_multiplier"] * limited["drop_rate"]
                ) / combined_drop_rate
                await connection.execute(
                    update(Rarity.__table__)
                    .where(Rarity.__table__.c.id == SSR_ID)
                    .values(
                        drop_rate=combined_drop_rate,
                        luck_multiplier=combined_luck_multiplier,
                        value=max(ssr["value"], limited["value"]),
                    )
                )
                await connection.execute(
                    delete(Rarity.__table__).where(
                        Rarity.__table__.c.id == MERGED_RARITY_ID
                    )
                )

            for rarity_id, (_, target_name) in RARITY_RENAMES.items():
                if rarity_id in by_id and rarity_id != MERGED_RARITY_ID:
                    await connection.execute(
                        update(Rarity.__table__)
                        .where(Rarity.__table__.c.id == rarity_id)
                        .values(name=target_name)
                    )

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
    await rename_rarities(database_url)
    print("Rarities renamed to C/B/S/SR/SSR; rarity 6 merged into SSR.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
