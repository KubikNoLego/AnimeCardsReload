#!/usr/bin/env python3
"""Интерактивное добавление карт из папки вселенной в базу данных."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from animecards.database.models import Card, Rarity, Verse  # noqa: E402
from animecards.database.models.paths import CARDS_DIR  # noqa: E402

ENV_FILES = (
    ROOT / "src" / "animecards" / ".env",
    ROOT / "src" / "animecards" / "backend" / ".env",
)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
RARITY_ALIASES = {
    "c": "C",
    "с": "C",
    "common": "C",
    "b": "B",
    "uncommon": "B",
    "s": "S",
    "mythic": "S",
    "sr": "SR",
    "legend": "SR",
    "ssr": "SSR",
    "hrono": "SSR",
    "limited": "SSR",
}


@dataclass(frozen=True)
class CardDraft:
    name: str
    rarity_code: str
    icon: str
    shiny_icon: str | None


@dataclass
class _IconPair:
    name: str
    rarity_code: str
    icon: str | None = None
    shiny_icon: str | None = None


def _read_database_url() -> str | None:
    if database_url := os.environ.get("DB_URL"):
        return database_url

    for env_file in ENV_FILES:
        if not env_file.is_file():
            continue
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and key.strip() == "DB_URL":
                return value.strip().strip("\"'")
    return None


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername == "sqlite":
        url = url.set(drivername="sqlite+aiosqlite")
    elif url.drivername in {"postgresql", "postgres"}:
        url = url.set(drivername="postgresql+asyncpg")
    return url.render_as_string(hide_password=False)


def _scan_card_folder(folder: Path) -> list[CardDraft]:
    pairs: dict[tuple[str, str], _IconPair] = {}
    image_files = sorted(
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.casefold() in IMAGE_SUFFIXES
    )
    if not image_files:
        raise ValueError(f"В папке «{folder.name}» не найдены изображения карт.")

    errors: list[str] = []
    for path in image_files:
        stem = path.stem
        is_shiny = stem.casefold().endswith("(shiny)")
        if is_shiny:
            stem = stem[: -len("(shiny)")]

        if not stem.casefold().startswith("card_"):
            errors.append(f"{path.name}: имя должно начинаться с «card_».")
            continue

        card_part = stem[len("card_") :]
        if "_" not in card_part:
            errors.append(f"{path.name}: не указан суффикс редкости.")
            continue

        raw_name, raw_rarity = card_part.rsplit("_", 1)
        rarity_code = RARITY_ALIASES.get(raw_rarity.casefold())
        name = raw_name.replace("_", " ").strip()
        if not name or rarity_code is None:
            errors.append(
                f"{path.name}: неизвестная редкость «{raw_rarity}» "
                "или пустое имя персонажа."
            )
            continue

        key = (name, rarity_code)
        pair = pairs.setdefault(key, _IconPair(name, rarity_code))
        attribute = "shiny_icon" if is_shiny else "icon"
        if getattr(pair, attribute) is not None:
            errors.append(
                f"{path.name}: для «{name}» уже задан "
                f"{'shiny-' if is_shiny else ''}значок редкости {rarity_code}."
            )
            continue
        setattr(pair, attribute, path.name)

    drafts: list[CardDraft] = []
    for pair in pairs.values():
        if pair.icon is None:
            errors.append(
                f"Для «{pair.name}» редкости {pair.rarity_code} "
                "есть shiny-значок, но нет обычного."
            )
            continue
        drafts.append(
            CardDraft(
                name=pair.name,
                rarity_code=pair.rarity_code,
                icon=pair.icon,
                shiny_icon=pair.shiny_icon,
            )
        )

    if errors:
        raise ValueError("Ошибки в именах файлов:\n  " + "\n  ".join(errors))
    return drafts


async def add_cards(
    database_url: str,
    verse_name: str,
    drafts: list[CardDraft],
) -> tuple[int, int, int, bool]:
    engine = create_async_engine(_async_database_url(database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sessionmaker() as session, session.begin():
            rarity_codes = {draft.rarity_code for draft in drafts}
            rarities = list(
                (
                    await session.scalars(
                        select(Rarity).where(Rarity.name.in_(rarity_codes))
                    )
                ).all()
            )
            rarity_by_code = {rarity.name: rarity for rarity in rarities}
            missing_rarities = rarity_codes - rarity_by_code.keys()
            if missing_rarities:
                raise ValueError(
                    "В базе не найдены редкости: "
                    + ", ".join(sorted(missing_rarities))
                )

            verse = await session.scalar(
                select(Verse).where(Verse.name == verse_name)
            )
            verse_created = verse is None
            if verse is None:
                verse = Verse(name=verse_name)
                session.add(verse)
                await session.flush()

            existing_cards = list(
                (
                    await session.scalars(
                        select(Card).where(Card.verse_id == verse.id)
                    )
                ).all()
            )
            cards_by_icon = {card.icon: card for card in existing_cards}
            imported = 0
            skipped = 0
            shiny_added = 0

            for draft in drafts:
                existing = cards_by_icon.get(draft.icon)
                if existing is not None:
                    skipped += 1
                    if draft.shiny_icon and existing.shiny_icon is None:
                        existing.shiny_icon = draft.shiny_icon
                        shiny_added += 1
                    elif (
                        draft.shiny_icon
                        and existing.shiny_icon != draft.shiny_icon
                    ):
                        raise ValueError(
                            f"У карты «{draft.name}» уже задан другой shiny-значок: "
                            f"{existing.shiny_icon}"
                        )
                    continue

                card = Card(
                    name=draft.name,
                    value=rarity_by_code[draft.rarity_code].value,
                    verse_id=verse.id,
                    rarity_id=rarity_by_code[draft.rarity_code].id,
                    icon=draft.icon,
                    shiny_icon=draft.shiny_icon,
                    droppable=True,
                )
                session.add(card)
                cards_by_icon[draft.icon] = card
                imported += 1

        return imported, skipped, shiny_added, verse_created
    finally:
        await engine.dispose()


def _choose_folder() -> Path | None:
    folders = sorted(
        (
            path
            for path in CARDS_DIR.iterdir()
            if path.is_dir() and not path.is_symlink()
        ),
        key=lambda path: path.name.casefold(),
    )
    if not folders:
        raise ValueError(
            f"Папки вселенных не найдены. Создайте папку в {CARDS_DIR}."
        )

    while True:
        print("\n=== Добавление карт ===")
        for index, folder in enumerate(folders, start=1):
            print(f"{index}. {folder.name}")
        print("0. Выход")

        try:
            selection = input("Выберите папку: ").strip()
        except EOFError:
            return None
        if selection == "0":
            return None
        try:
            index = int(selection)
        except ValueError:
            print("Введите номер папки из списка.")
            continue
        if not 1 <= index <= len(folders):
            print("Папка с таким номером не найдена.")
            continue
        return folders[index - 1]


async def _run(database_url: str) -> None:
    folder = _choose_folder()
    if folder is None:
        return

    drafts = _scan_card_folder(folder)
    print(f"\nВселенная: {folder.name}")
    print(f"Карт к обработке: {len(drafts)}")
    for draft in drafts:
        shiny = " + shiny" if draft.shiny_icon else ""
        print(f"  {draft.name} — {draft.rarity_code}{shiny}")

    confirmation = input("\nДобавить эти карты в базу? [y/N]: ").strip().lower()
    if confirmation not in {"y", "yes", "д", "да"}:
        print("Импорт отменён.")
        return

    imported, skipped, shiny_added, verse_created = await add_cards(
        database_url,
        folder.name,
        drafts,
    )
    verse_status = "создана" if verse_created else "уже была в базе"
    print(
        f"Вселенная {verse_status}. Добавлено карт: {imported}; "
        f"уже существовало: {skipped}; shiny добавлено существующим картам: "
        f"{shiny_added}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="URL базы; по умолчанию используется DB_URL или DB_URL из .env",
    )
    args = parser.parse_args()
    database_url = args.database_url or _read_database_url()
    if not database_url:
        parser.error(
            "не найден DB_URL; задайте переменную окружения, "
            ".env или --database-url"
        )
    try:
        asyncio.run(_run(database_url))
    except (OSError, SQLAlchemyError, ValueError) as error:
        parser.exit(1, f"Ошибка импорта: {error}\n")


if __name__ == "__main__":
    main()
