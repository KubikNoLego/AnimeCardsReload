#!/usr/bin/env python3
"""Migrate users, cards, verses, and titles from the legacy PostgreSQL dump."""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from animecards.database.models import (
    Banner,
    BannerCard,
    Base,
    Card,
    CardType,
    Clan,
    ClanInvitation,
    ClanMember,
    Profile,
    Rarity,
    Title,
    User,
    UserCard,
    UserTitle,
    Verse,
)

COPY_HEADER = re.compile(
    r"^COPY public\.(?P<table>\w+) \((?P<columns>[^)]+)\) FROM stdin;$"
)
SOURCE_TABLES = {
    "cards",
    "profiles",
    "rarities",
    "titles",
    "usercards",
    "users",
    "verses",
}

# Keep IDs 3/4/5 aligned with the game's S/SR/SSR pity thresholds.
RARITY_SETTINGS: dict[str, tuple[int, str, int, float, int]] = {
    "Обычный": (1, "C", 5400, 1.0, 1),
    "Редкий": (2, "B", 3000, 1.1, 5),
    "Мифический": (3, "S", 1200, 1.25, 15),
    "Легендарный": (4, "SR", 330, 1.5, 35),
    "Хроно": (5, "SSR", 60, 1.8, 75),
    "Лимитированный": (5, "SSR", 10, 2.0, 120),
}

ICON_RARITY_SUFFIXES = {
    "common": "C",
    "c": "C",
    "uncommon": "B",
    "b": "B",
    "mythic": "S",
    "s": "S",
    "legend": "SR",
    "sr": "SR",
    "hrono": "SSR",
    "limited": "SSR",
    "ssr": "SSR",
}

TITLE_BUFF_TARGETS = {
    "b": "luck_boost",
    "f": "luck_boost",
    "t": "time_skip",
    "y": "yen_boost",
}

EMPTY_ONLY_TABLES = (
    User,
    UserCard,
    Card,
    Banner,
    BannerCard,
    Rarity,
    Verse,
    Title,
    Profile,
    UserTitle,
    Clan,
    ClanMember,
    ClanInvitation,
)

SEQUENCE_TABLES = (
    "users",
    "cards",
    "usercards",
    "rarities",
    "verses",
    "titles",
    "banners",
    "banner_cards",
)

SKIPPED_CARD_ID = 71
VIDEO_ICON_SUFFIXES = {".mp4"}
SHINY_CARD_BASE_IDS = {122: 95, 362: 352}
CARD_RARITY_OVERRIDES = {9: 4}
CARD_ICON_RARITY_OVERRIDES = {9: "SR"}


def _decode_copy_field(raw: str) -> str | None:
    if raw == r"\N":
        return None

    decoded: list[str] = []
    index = 0
    escapes = {
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "\\": "\\",
    }

    while index < len(raw):
        if raw[index] != "\\":
            decoded.append(raw[index])
            index += 1
            continue

        index += 1
        if index == len(raw):
            decoded.append("\\")
            break

        marker = raw[index]
        if marker in escapes:
            decoded.append(escapes[marker])
            index += 1
        elif marker == "x":
            match = re.match(r"[0-9A-Fa-f]{1,2}", raw[index + 1 :])
            if match is None:
                decoded.append("x")
                index += 1
            else:
                decoded.append(chr(int(match.group(), 16)))
                index += 1 + len(match.group())
        elif marker in "01234567":
            match = re.match(r"[0-7]{1,3}", raw[index:])
            assert match is not None
            decoded.append(chr(int(match.group(), 8)))
            index += len(match.group())
        else:
            decoded.append(marker)
            index += 1

    return "".join(decoded)


def read_copy_tables(dump_path: Path) -> dict[str, list[dict[str, str | None]]]:
    tables: dict[str, list[dict[str, str | None]]] = {}
    with dump_path.open(encoding="utf-8") as dump:
        line_number = 0
        while line := dump.readline():
            line_number += 1
            header = COPY_HEADER.match(line.rstrip("\n"))
            if header is None:
                continue

            table = header.group("table")
            columns = [column.strip() for column in header.group("columns").split(",")]
            rows: list[dict[str, str | None]] = []
            while row_line := dump.readline():
                line_number += 1
                row_line = row_line.rstrip("\r\n")
                if row_line == r"\.":
                    break
                fields = row_line.split("\t")
                if len(fields) != len(columns):
                    raise ValueError(
                        f"{dump_path}:{line_number}: expected {len(columns)} "
                        f"fields in {table}, got {len(fields)}"
                    )
                if table in SOURCE_TABLES:
                    rows.append(
                        dict(
                            zip(
                                columns, (_decode_copy_field(field) for field in fields)
                            )
                        )
                    )
            else:
                raise ValueError(f"{dump_path}:{line_number}: unterminated COPY block")

            if table in SOURCE_TABLES:
                if table in tables:
                    raise ValueError(f"{dump_path}: duplicate COPY block for {table}")
                tables[table] = rows

    missing = SOURCE_TABLES - tables.keys()
    if missing:
        raise ValueError(
            f"{dump_path}: missing COPY data for {', '.join(sorted(missing))}"
        )
    return tables


def _value(row: dict[str, str | None], key: str) -> str:
    value = row.get(key)
    if value is None:
        raise ValueError(f"Required source field {key!r} is NULL or missing")
    return value


def _integer(row: dict[str, str | None], key: str) -> int:
    return int(_value(row, key))


def _boolean(row: dict[str, str | None], key: str) -> bool:
    value = _value(row, key)
    if value not in {"t", "f", "true", "false"}:
        raise ValueError(f"Invalid boolean value for {key}: {value!r}")
    return value in {"t", "true"}


def _timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace(" ", "T", 1))


def _migrate_card_icon(
    icon: str,
    *,
    shiny: bool,
    rarity_suffix_override: str | None = None,
) -> tuple[str, str | None]:
    icon_path = Path(icon)
    stem = icon_path.stem.removesuffix("(shiny)")
    if "_" not in stem:
        raise ValueError(f"Card icon has no rarity suffix: {icon!r}")

    prefix, legacy_suffix = stem.rsplit("_", 1)
    try:
        rarity_suffix = (
            rarity_suffix_override or ICON_RARITY_SUFFIXES[legacy_suffix.casefold()]
        )
    except KeyError as error:
        raise ValueError(
            f"Unknown card icon rarity suffix in {icon!r}: {legacy_suffix!r}"
        ) from error

    icon_name = f"{prefix}_{rarity_suffix}{icon_path.suffix}"
    shiny_name = f"{prefix}_{rarity_suffix}(shiny){icon_path.suffix}" if shiny else None
    return icon_name, shiny_name


def _strip_emoji(value: str) -> str:
    value = re.sub(r"[#*0-9]\ufe0f?\u20e3", "", value)
    value = "".join(
        character
        for character in value
        if unicodedata.category(character) not in {"So", "Sk"}
        and character not in {"\ufe0e", "\ufe0f", "\u200d", "\u20e3"}
        and not "\U000e0020" <= character <= "\U000e007f"
    )
    return re.sub(r"\s+", " ", value).strip()


def _title_buff(target: str, amount: int) -> tuple[str, int | float]:
    try:
        buff_name = TITLE_BUFF_TARGETS[target]
    except KeyError as error:
        raise ValueError(f"Unknown legacy title buff target {target!r}") from error

    if buff_name == "time_skip":
        value: int | float = -min(5, max(1, amount // 5))
    else:
        cap = 20 if buff_name == "luck_boost" else 25
        value = min(cap, max(0, amount)) / 100
    return buff_name, value


def build_target_rows(
    tables: dict[str, list[dict[str, str | None]]],
) -> dict[str, list[dict[str, Any]]]:
    source_rarities = tables["rarities"]
    rarity_id_by_name: dict[str, int] = {}
    rarity_id_map: dict[int, int] = {}
    rarities_by_id: dict[int, dict[str, Any]] = {}
    for row in source_rarities:
        source_id = _integer(row, "id")
        name = _value(row, "name")
        try:
            rarity_id, target_name, drop_rate, luck_multiplier, value = RARITY_SETTINGS[
                name
            ]
        except KeyError as error:
            raise ValueError(f"Unsupported source rarity {name!r}") from error
        if name in rarity_id_by_name or source_id in rarity_id_map:
            raise ValueError(f"Duplicate source rarity {name!r} or ID {source_id}")
        rarity_id_by_name[name] = rarity_id
        rarity_id_map[source_id] = rarity_id
        rarity = rarities_by_id.setdefault(
            rarity_id,
            {
                "id": rarity_id,
                "name": target_name,
                "drop_rate": 0,
                "luck_multiplier": 0.0,
                "value": 0,
            },
        )
        if rarity["name"] != target_name:
            raise ValueError(f"Conflicting target names for rarity ID {rarity_id}")
        old_rate = rarity["drop_rate"]
        rarity["drop_rate"] += drop_rate
        rarity["luck_multiplier"] = (
            rarity["luck_multiplier"] * old_rate + luck_multiplier * drop_rate
        ) / rarity["drop_rate"]
        rarity["value"] = max(rarity["value"], value)

    if set(rarity_id_by_name) != set(RARITY_SETTINGS):
        missing = set(RARITY_SETTINGS) - set(rarity_id_by_name)
        raise ValueError(
            f"Source dump is missing rarities: {', '.join(sorted(missing))}"
        )
    rarities = sorted(rarities_by_id.values(), key=lambda rarity: rarity["id"])

    verses = []
    verse_id_by_source_name: dict[str, int] = {}
    verse_names: set[str] = set()
    for row in tables["verses"]:
        verse_id = _integer(row, "id")
        source_name = _value(row, "name")
        name = _strip_emoji(source_name)
        if not name:
            raise ValueError(f"Verse {verse_id} has no name after removing emoji")
        if source_name in verse_id_by_source_name or name in verse_names:
            raise ValueError(f"Duplicate verse name after removing emoji: {name!r}")
        verse_id_by_source_name[source_name] = verse_id
        verse_names.add(name)
        verses.append({"id": verse_id, "name": name, "daily": verse_id == 1})
    verse_ids = {row["id"] for row in verses}
    if len(verse_ids) != len(verses):
        raise ValueError("Duplicate verse IDs in source dump")

    source_cards = {_integer(row, "id"): row for row in tables["cards"]}
    if len(source_cards) != len(tables["cards"]):
        raise ValueError("Duplicate card IDs in source dump")

    skipped_card_ids = {SKIPPED_CARD_ID} | {
        card_id
        for card_id, row in source_cards.items()
        if Path(_value(row, "icon")).suffix.casefold() in VIDEO_ICON_SUFFIXES
    }

    shiny_base_by_id: dict[int, int] = {}
    source_card_ids_by_icon: dict[tuple[str, str], list[int]] = {}
    for source_id, row in source_cards.items():
        if source_id not in skipped_card_ids and not _boolean(row, "shiny"):
            key = (_value(row, "verse_name"), Path(_value(row, "icon")).stem)
            source_card_ids_by_icon.setdefault(key, []).append(source_id)

    for source_id, row in source_cards.items():
        if source_id in skipped_card_ids or not _boolean(row, "shiny"):
            continue
        if source_id in SHINY_CARD_BASE_IDS:
            base_id = SHINY_CARD_BASE_IDS[source_id]
        else:
            matching_card = [
                candidate_id
                for candidate_id, candidate in source_cards.items()
                if candidate_id != source_id
                and not _boolean(candidate, "shiny")
                and candidate["verse_name"] == row["verse_name"]
                and candidate["name"] == row["name"]
                and candidate["rarity_name"] == row["rarity_name"]
            ]
            if len(matching_card) == 1:
                base_id = matching_card[0]
            else:
                icon_path = Path(_value(row, "icon"))
                base_icon_stem = icon_path.stem.removesuffix("(shiny)")
                matches = source_card_ids_by_icon.get(
                    (_value(row, "verse_name"), base_icon_stem), []
                )
                if len(matches) != 1:
                    raise ValueError(
                        f"Shiny card {source_id} must match exactly one base card; "
                        f"found by name/rarity={matching_card}, by icon={matches}"
                    )
                base_id = matches[0]
        if base_id not in source_cards or _boolean(source_cards[base_id], "shiny"):
            raise ValueError(
                f"Shiny card {source_id} refers to invalid base card {base_id}"
            )
        if base_id in skipped_card_ids:
            skipped_card_ids.add(source_id)
            continue
        shiny_base_by_id[source_id] = base_id

    missing_shiny_bases = set(SHINY_CARD_BASE_IDS.values()) - source_cards.keys()
    if missing_shiny_bases:
        raise ValueError(
            f"Missing base cards for explicit shiny variants: "
            f"{sorted(missing_shiny_bases)}"
        )

    shiny_icon_by_base_id = {
        base_id: _migrate_card_icon(_value(source_cards[shiny_id], "icon"), shiny=True)[
            1
        ]
        for shiny_id, base_id in shiny_base_by_id.items()
    }

    cards: list[dict[str, Any]] = []
    card_ids: set[int] = set()
    for card_id, row in source_cards.items():
        if card_id in skipped_card_ids or card_id in shiny_base_by_id:
            continue

        verse_name = _value(row, "verse_name")
        rarity_name = _value(row, "rarity_name")
        if verse_name not in verse_id_by_source_name:
            raise ValueError(f"Card {card_id} refers to unknown verse {verse_name!r}")
        if rarity_name not in rarity_id_by_name:
            raise ValueError(f"Card {card_id} refers to unknown rarity {rarity_name!r}")

        rarity_id = CARD_RARITY_OVERRIDES.get(card_id, rarity_id_by_name[rarity_name])
        icon, inferred_shiny_icon = _migrate_card_icon(
            _value(row, "icon"),
            shiny=False,
            rarity_suffix_override=CARD_ICON_RARITY_OVERRIDES.get(card_id),
        )
        shiny_icon = shiny_icon_by_base_id.get(card_id, inferred_shiny_icon)
        if card_id == 352 and shiny_icon_by_base_id.get(card_id) is None:
            raise ValueError("Card 352 must have its shiny variant at source card 362")
        card_ids.add(card_id)
        cards.append(
            {
                "id": card_id,
                "name": _value(row, "name"),
                "value": _integer(row, "value"),
                "card_type": CardType.STANDARD,
                "verse_id": verse_id_by_source_name[verse_name],
                "rarity_id": rarity_id,
                "icon": icon,
                "shiny_icon": shiny_icon,
                "droppable": _boolean(row, "can_drop"),
            }
        )

    users = [
        {
            "id": _integer(row, "id"),
            "username": row.get("username"),
            "name": _value(row, "name"),
            "next_open_at": None,
            "balance": _integer(row, "balance"),
            "wins": _integer(row, "pvp_wins"),
        }
        for row in tables["users"]
    ]
    user_ids = {row["id"] for row in users}
    if len(user_ids) != len(users):
        raise ValueError("Duplicate user IDs in source dump")

    titles: list[dict[str, Any]] = []
    title_ids: set[int] = set()
    for row in tables["titles"]:
        title_id = _integer(row, "id")
        if title_id in title_ids:
            raise ValueError(f"Duplicate title ID {title_id}")
        title_ids.add(title_id)

        buffs: dict[str, int | float] = {}
        for amount_column, target_column in (
            ("buff1", "target1"),
            ("buff2", "target2"),
        ):
            amount = row.get(amount_column)
            target = row.get(target_column)
            if amount is None and target is None:
                continue
            if amount is None or target is None:
                raise ValueError(f"Title {title_id} has an incomplete buff pair")
            buff_name, buff_value = _title_buff(target, int(amount))
            buffs[buff_name] = buffs.get(buff_name, 0) + buff_value

        source_rarity_id = _integer(row, "rarity_id")
        if source_rarity_id not in rarity_id_map:
            raise ValueError(
                f"Title {title_id} refers to unknown rarity {source_rarity_id}"
            )
        titles.append(
            {
                "id": title_id,
                "title": _value(row, "title"),
                "buffs": buffs,
                "rarity_id": rarity_id_map[source_rarity_id],
                "droppable": _boolean(row, "droppable"),
            }
        )

    profiles: list[dict[str, Any]] = []
    profile_user_ids: set[int] = set()
    for row in tables["profiles"]:
        user_id = _integer(row, "user_id")
        if user_id not in user_ids:
            raise ValueError(f"Profile refers to unknown user {user_id}")
        if user_id in profile_user_ids:
            raise ValueError(f"Duplicate profile for user {user_id}")
        profile_user_ids.add(user_id)
        title_id = row.get("title_id")
        if title_id is not None and int(title_id) not in title_ids:
            raise ValueError(
                f"Profile for user {user_id} refers to unknown title {title_id}"
            )
        profiles.append(
            {
                "id": user_id,
                "title_id": int(title_id) if title_id is not None else None,
                "joined": _timestamp(_value(row, "joined")),
            }
        )
    if {row["id"] for row in profiles} != user_ids:
        raise ValueError("Source dump must contain exactly one profile for each user")

    usercards_by_owner_card: dict[tuple[int, int], dict[str, Any]] = {}
    usercard_ids: set[int] = set()
    for row in tables["usercards"]:
        usercard_id = _integer(row, "id")
        user_id = _integer(row, "user_id")
        source_card_id = _integer(row, "card_id")
        if usercard_id in usercard_ids:
            raise ValueError(f"Duplicate usercard ID {usercard_id}")
        if user_id not in user_ids:
            raise ValueError(f"Usercard {usercard_id} refers to unknown user {user_id}")
        usercard_ids.add(usercard_id)
        if source_card_id in skipped_card_ids:
            continue
        card_id = shiny_base_by_id.get(source_card_id, source_card_id)
        if card_id not in card_ids:
            raise ValueError(
                f"Usercard {usercard_id} refers to unknown card {source_card_id}"
            )
        key = (user_id, card_id)
        usercard = usercards_by_owner_card.get(key)
        if usercard is None:
            usercards_by_owner_card[key] = {
                "id": usercard_id,
                "user_id": user_id,
                "card_id": card_id,
                "shiny": source_card_id in shiny_base_by_id,
                "quantity": 1,
            }
        else:
            usercard["quantity"] += 1
            usercard["shiny"] |= source_card_id in shiny_base_by_id

    usercards = list(usercards_by_owner_card.values())
    banners = [
        {"id": 1, "name": "Стандартный", "image": None, "verse_id": 1},
        {"id": 2, "name": "Сезонный", "image": None, "verse_id": 14},
    ]
    verse_ids = {verse["id"] for verse in verses}
    if not {banner["verse_id"] for banner in banners} <= verse_ids:
        raise ValueError("Missing verse 1 or 14 required by standard/seasonal banners")
    return {
        "rarities": rarities,
        "verses": verses,
        "users": users,
        "titles": titles,
        "cards": cards,
        "profiles": profiles,
        "usercards": usercards,
        "banners": banners,
        "banner_cards": [],
    }


def _async_database_url(raw_url: str) -> str:
    url = make_url(raw_url)
    if url.drivername in {"sqlite", "postgresql", "postgres"}:
        driver = "aiosqlite" if url.drivername == "sqlite" else "asyncpg"
        dialect = "sqlite" if driver == "aiosqlite" else "postgresql"
        url = url.set(drivername=f"{dialect}+{driver}")
    return url.render_as_string(hide_password=False)


async def migrate(target_url: str, rows: dict[str, list[dict[str, Any]]]) -> None:
    engine = create_async_engine(_async_database_url(target_url))
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            for model in EMPTY_ONLY_TABLES:
                count = await connection.scalar(
                    select(text("count(*)")).select_from(model.__table__)
                )
                if count:
                    raise RuntimeError(
                        f"Target table {model.__tablename__!r} is not empty "
                        f"({count} rows); use a fresh database"
                    )

            for table, model in (
                ("rarities", Rarity),
                ("verses", Verse),
                ("banners", Banner),
                ("users", User),
                ("titles", Title),
                ("cards", Card),
                ("profiles", Profile),
                ("usercards", UserCard),
            ):
                if rows[table]:
                    await connection.execute(insert(model), rows[table])

            if connection.dialect.name == "postgresql":
                for table in SEQUENCE_TABLES:
                    await connection.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                            f"COALESCE(MAX(id), 1), COUNT(*) > 0) FROM {table}"
                        )
                    )
    finally:
        await engine.dispose()


async def _run(args: argparse.Namespace) -> None:
    dump_path = args.dump.resolve()
    rows = build_target_rows(read_copy_tables(dump_path))
    target_url = (
        args.database_url
        or os.environ.get("MIGRATION_DATABASE_URL")
        or os.environ.get("DB_URL")
    )
    if not target_url:
        raise ValueError("Set MIGRATION_DATABASE_URL or DB_URL, or pass --database-url")

    await migrate(target_url, rows)
    print(
        "Migration complete: "
        + ", ".join(f"{table}={len(table_rows)}" for table, table_rows in rows.items())
        + "; clans were not imported"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "dump",
        nargs="?",
        type=Path,
        default=ROOT / "backup_20261106_040000.sql",
        help="legacy pg_dump file (default: backup_20261106_040000.sql)",
    )
    parser.add_argument(
        "--database-url",
        help="target URL; otherwise MIGRATION_DATABASE_URL or DB_URL is used",
    )
    args = parser.parse_args()
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
