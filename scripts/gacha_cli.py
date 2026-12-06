#!/usr/bin/env python3
"""Интерактивная проверка гачи и реальное тестовое открытие баннера."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.backend.services.buffsservice import UserBuffs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from animecards.backend.bot.utils.settings import Settings
from animecards.backend.services.bannerservice import BannerService
from animecards.backend.services.gachaservice import GachaService
from animecards.database.models import Banner, BannerPity, Card, Rarity

ENV_FILE = ROOT / "src" / "animecards" / "backend" / ".env"


def _read_database_url() -> str | None:
    if database_url := os.environ.get("DB_URL"):
        return database_url

    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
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


def _read_int(prompt: str, *, minimum: int = 0) -> int | None:
    raw_value = input(prompt).strip()
    try:
        value = int(raw_value)
    except ValueError:
        print("Введите целое число.")
        return None

    if value < minimum:
        print(f"Значение должно быть не меньше {minimum}.")
        return None
    return value


def _print_card(card: Card, shiny: bool) -> None:
    marker = " ✨ shiny" if shiny else ""
    print(
        f"  #{card.id} {card.name} | {card.rarity.name} | "
        f"{card.card_type.value} | {card.verse.name}{marker}"
    )


def _rarities_in_pool(pool: list[Card]) -> dict[int, Rarity]:
    return {card.rarity.id: card.rarity for card in pool}


def _print_pool(pool: list[Card]) -> None:
    counts = Counter((card.rarity.name, card.card_type.value) for card in pool)
    print(f"Карт в пуле: {len(pool)}")
    for (rarity_name, card_type), count in sorted(counts.items()):
        print(f"  {rarity_name} / {card_type}: {count}")


def _simulate_opening(
    gacha: GachaService,
    pool: list[Card],
    ssr_pity: int,
    sr_pity: int,
    s_pity: int,
    has_duplicator: bool,
) -> None:
    available_rarities = _rarities_in_pool(pool)
    configured_rarities = gacha.rarities
    gacha.rarities = available_rarities
    pity = BannerPity(
        user_id=0,
        banner_id=0,
        ssr=ssr_pity,
        sr=sr_pity,
        s=s_pity,
    )

    guarantees = (
        (pity.s, Settings.gacha.pity_s, Settings.rarities.get("S", 3)),
        (pity.sr, Settings.gacha.pity_sr, Settings.rarities.get("SR", 4)),
        (pity.ssr, Settings.gacha.pity_ssr, Settings.rarities.get("SSR", 5)),
    )
    try:
        for current, threshold, rarity_id in guarantees:
            if current == threshold and rarity_id not in available_rarities:
                raise LookupError(
                    f"Pity гарантирует редкость id={rarity_id}, "
                    "но карт этой редкости нет в пуле."
                )

        rarity = gacha.select_rarity(pity)
        selected_cards = gacha.select_cards(
            pool,
            [rarity],
            has_duplicator=has_duplicator,
        )
    finally:
        gacha.rarities = configured_rarities

    pity.ssr += 1
    pity.sr += 1
    pity.s += 1
    pity_field = {
        Settings.rarities.get("S", 3): "s",
        Settings.rarities.get("SR", 4): "sr",
        Settings.rarities.get("SSR", 5): "ssr",
    }.get(rarity.id)
    if pity_field:
        setattr(pity, pity_field, 0)

    print(f"\nРезультат тестового открытия — {rarity.name}:")
    for card, shiny in selected_cards:
        _print_card(card, shiny)
    print(
        "Pity после открытия (только для этой симуляции): "
        f"SSR={pity.ssr}, SR={pity.sr}, S={pity.s}."
    )
    print("Открытие не сохранено: инвентарь, баланс и история не изменялись.")


async def _run_menu(database_url: str) -> None:
    engine = create_async_engine(_async_database_url(database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    gacha = GachaService(sessionmaker)
    banner_service = BannerService(sessionmaker)

    try:
        async with sessionmaker() as session:
            banners = list(
                (await session.scalars(select(Banner).order_by(Banner.id))).all()
            )
            rarities = list(
                (await session.scalars(select(Rarity).order_by(Rarity.id))).all()
            )
        if not banners:
            print("В базе данных нет баннеров.")
            return

        banner_by_id = {banner.id: banner for banner in banners}
        selected_banner: Banner | None = None
        pool: list[Card] = []
        rarity_by_id: dict[int, Rarity] = {}
        gacha.rarities = {rarity.id: rarity for rarity in rarities}

        while True:
            current = (
                f"{selected_banner.id}: {selected_banner.name}"
                if selected_banner
                else "не выбран"
            )
            print(
                "\n=== Ручная проверка гачи ===\n"
                f"Баннер: {current}\n"
                "1. Выбрать баннер\n"
                "2. Показать пул карт\n"
                "3. Случайно выбрать карту заданной редкости\n"
                "4. Проверить выбор редкости и pity\n"
                "5. Проверить шанс shiny статистически\n"
                "6. Симулировать одно открытие (без сохранения)\n"
                "7. Выполнить реальное открытие (изменит БД)\n"
                "0. Выход"
            )
            choice = input("> ").strip()

            if choice == "0":
                return

            if choice == "1":
                for banner in banners:
                    print(f"  {banner.id}: {banner.name}")
                banner_id = _read_int("ID баннера: ", minimum=1)
                if banner_id is None:
                    continue
                selected_banner = banner_by_id.get(banner_id)
                if selected_banner is None:
                    print("Баннер с таким ID не найден.")
                    continue
                pool = await banner_service.get_card_pool(selected_banner)
                rarity_by_id = _rarities_in_pool(pool)
                print(f"Выбран баннер «{selected_banner.name}».")
                _print_pool(pool)
                continue

            if choice == "2":
                if not pool:
                    print("Сначала выберите баннер.")
                    continue
                _print_pool(pool)
                continue

            if choice == "3":
                if not pool:
                    print("Сначала выберите баннер.")
                    continue
                _print_pool(pool)
                rarity_id = _read_int("ID редкости: ", minimum=1)
                if rarity_id is None:
                    continue
                rarity = rarity_by_id.get(rarity_id)
                if rarity is None:
                    print("В выбранном пуле нет такой редкости.")
                    continue
                duplicator = input("Использовать дубликатор? [y/N]: ").strip().lower()
                selected = gacha.select_cards(
                    pool,
                    [rarity],
                    has_duplicator=duplicator in {"y", "yes", "д", "да"},
                )
                print("Результат выбора:")
                for card, shiny in selected:
                    _print_card(card, shiny)
                continue

            if choice == "4":
                if not pool or selected_banner is None:
                    print("Сначала выберите баннер.")
                    continue
                print("Введите текущие счётчики pity (0 или больше).")
                ssr = _read_int("SSR: ")
                sr = _read_int("SR: ")
                s = _read_int("S: ")
                if None in {ssr, sr, s}:
                    continue
                pity = BannerPity(
                    user_id=0,
                    banner_id=selected_banner.id,
                    ssr=ssr,
                    sr=sr,
                    s=s,
                )
                rarity = gacha.select_rarity(pity)
                print(
                    f"Выбрана редкость: {rarity.name}. "
                    f"Счётчики после выбора: SSR={pity.ssr}, "
                    f"SR={pity.sr}, S={pity.s}."
                )
                if rarity.id not in rarity_by_id:
                    print("В пуле выбранного баннера карт этой редкости нет.")
                continue

            if choice == "5":
                trials = _read_int("Количество проверок (минимум 1): ", minimum=1)
                if trials is None:
                    continue
                shiny_count = sum(
                    gacha.select_shiny(UserBuffs()) for _ in range(trials)
                )
                percentage = shiny_count / trials * 100
                print(
                    f"Shiny: {shiny_count}/{trials} ({percentage:.2f}%), "
                    f"заданный шанс: {Settings.gacha.shiny_chance:.2%}."
                )
                continue

            if choice == "6":
                if not pool:
                    print("Сначала выберите баннер.")
                    continue
                print("Введите pity, с которым начать симуляцию.")
                ssr = _read_int("SSR: ")
                sr = _read_int("SR: ")
                s = _read_int("S: ")
                if None in {ssr, sr, s}:
                    continue
                duplicator = (
                    input("Симулировать дубликатор для сезонной SSR? [y/N]: ")
                    .strip()
                    .lower()
                )
                try:
                    _simulate_opening(
                        gacha,
                        pool,
                        ssr,
                        sr,
                        s,
                        has_duplicator=duplicator in {"y", "yes", "д", "да"},
                    )
                except LookupError as error:
                    print(f"Не удалось выполнить симуляцию: {error}")
                continue

            if choice == "7":
                if selected_banner is None:
                    print("Сначала выберите баннер.")
                    continue
                user_id = _read_int("ID пользователя: ", minimum=1)
                amount = _read_int("Количество открытий: ", minimum=1)
                if user_id is None or amount is None:
                    continue
                confirmation = (
                    input(
                        f"Открыть баннер «{selected_banner.name}» "
                        f"{amount} раз для пользователя {user_id}? "
                        "Карты и pity будут сохранены. [y/N]: "
                    )
                    .strip()
                    .lower()
                )
                if confirmation not in {"y", "yes", "д", "да"}:
                    print("Открытие отменено.")
                    continue
                try:
                    yens, bonus, buff_yens, cards = await gacha.open_banner(
                        selected_banner.id, user_id, amount
                    )
                except (LookupError, ValueError) as error:
                    print(f"Не удалось открыть баннер: {error}")
                    continue
                print(f"\nОткрытие завершено: карт — {len(cards)}.")
                for card, shiny in cards:
                    _print_card(card, shiny)
                print(
                    f"Награда: {yens} ¥, бонус от баффа: {buff_yens} ¥, бонус: {bonus} ¥."
                )
                print(
                    "Карты и pity сохранены. Баланс пользователя "
                    "этот метод не изменяет."
                )
                continue

            print("Неизвестный пункт меню.")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        help="URL базы; по умолчанию используется DB_URL или DB_URL из backend/.env",
    )
    args = parser.parse_args()
    database_url = args.database_url or _read_database_url()
    if not database_url:
        parser.error(
            "не найден DB_URL; задайте переменную окружения, "
            "backend/.env или --database-url"
        )
    asyncio.run(_run_menu(database_url))


if __name__ == "__main__":
    main()
