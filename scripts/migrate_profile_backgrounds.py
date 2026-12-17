"""Move legacy profiles.background slugs into the backgrounds catalog."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from animecards.database.models import Background


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def migrate_profile_backgrounds(database_url: str) -> list[str]:
    engine = create_async_engine(_async_database_url(database_url))
    steps: list[str] = []
    try:
        async with engine.begin() as connection:
            table_names = await connection.run_sync(
                lambda sync_connection: set(inspect(sync_connection).get_table_names())
            )
            if "profiles" not in table_names:
                return steps

            if "backgrounds" not in table_names:
                await connection.run_sync(
                    lambda sync_connection: Background.__table__.create(
                        sync_connection, checkfirst=True
                    )
                )
                steps.append("created backgrounds table")

            columns = await connection.run_sync(
                lambda sync_connection: {
                    column["name"]
                    for column in inspect(sync_connection).get_columns("profiles")
                }
            )

            if "background_id" not in columns:
                await connection.execute(
                    text(
                        'ALTER TABLE "profiles" ADD COLUMN "background_id" INTEGER '
                        "REFERENCES backgrounds(id) ON DELETE SET NULL"
                    )
                )
                steps.append("added profiles.background_id")

            if "background" in columns:
                result = await connection.execute(
                    text(
                        "SELECT DISTINCT background FROM profiles "
                        "WHERE background IS NOT NULL AND background <> ''"
                    )
                )
                slugs = [row[0] for row in result]

                if engine.dialect.name == "postgresql":
                    insert_stmt = text(
                        "INSERT INTO backgrounds (code, name) VALUES (:code, :code) "
                        "ON CONFLICT (code) DO NOTHING"
                    )
                else:
                    insert_stmt = text(
                        "INSERT OR IGNORE INTO backgrounds (code, name) "
                        "VALUES (:code, :code)"
                    )
                for slug in slugs:
                    await connection.execute(insert_stmt, {"code": slug})

                if slugs:
                    update_result = await connection.execute(
                        text(
                            "UPDATE profiles SET background_id = ("
                            "SELECT id FROM backgrounds WHERE code = profiles.background"
                            ") WHERE background_id IS NULL"
                            " AND background IS NOT NULL AND background <> ''"
                        )
                    )
                    steps.append(f"linked {update_result.rowcount} profiles")

                await connection.execute(
                    text('ALTER TABLE "profiles" DROP COLUMN "background"')
                )
                steps.append("dropped profiles.background")
        return steps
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

    steps = await migrate_profile_backgrounds(database_url)
    if steps:
        print("Profile background migration: " + "; ".join(steps))
    else:
        print("No profile background changes needed; no changes made.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
