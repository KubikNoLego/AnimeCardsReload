"""Add the Fuji Kiseki deck-buff ability to an existing database.

Идемпотентен: умение ищется по имени, карта 477 привязывается только
если умение ещё не привязано. Повторный запуск ничего не меняет.
"""

from __future__ import annotations

import argparse
import asyncio
import os

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.database.models import Card, CardAbility
from animecards.schemas.pvp import CardEffectConfig, IncreaseOwnDeckValueEffect

CARD_ID = 477  # Фудзи Кисеки (SSR, сезонная)
ABILITY_NAME = "Воодушевление"
ABILITY_DESCRIPTION = (
    "С вероятностью 10% стоимость всех карт в колоде игрока повышается на 5%."
)


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def add_kiseki_ability(database_url: str) -> list[str]:
    engine = create_async_engine(_async_database_url(database_url))
    try:
        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
        changes: list[str] = []

        async with sessionmaker.begin() as session:
            card = await session.scalar(select(Card).where(Card.id == CARD_ID))
            if card is None:
                raise LookupError(f"Карта id={CARD_ID} не найдена")

            ability = await session.scalar(
                select(CardAbility).where(CardAbility.name == ABILITY_NAME)
            )
            if ability is None:
                ability = CardAbility(
                    name=ABILITY_NAME,
                    description=ABILITY_DESCRIPTION,
                    effect=CardEffectConfig(
                        root=IncreaseOwnDeckValueEffect(chance=0.1, percent=0.05)
                    ),
                )
                session.add(ability)
                await session.flush()
                changes.append(f"создано умение {ABILITY_NAME!r} (id={ability.id})")

            if card.ability_id is None:
                card.ability_id = ability.id
                changes.append(f"умение привязано к карте {card.name!r} (id={CARD_ID})")
            elif card.ability_id != ability.id:
                changes.append(
                    f"ВНИМАНИЕ: у карты {card.name!r} уже есть другое умение "
                    f"(id={card.ability_id}) — оно не заменено"
                )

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

    changes = await add_kiseki_ability(database_url)
    if changes:
        print("Kiseki ability changes:\n- " + "\n- ".join(changes))
    else:
        print("Kiseki ability already present; no changes made.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
