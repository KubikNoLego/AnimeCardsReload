import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from animecards.database.models import Card, Rarity, Verse
from add_cards import CardDraft, _scan_card_folder
from add_cards import add_cards


def test_scan_card_folder_pairs_shiny_icons_and_parses_legacy_rarity(
    tmp_path: Path,
) -> None:
    (tmp_path / "card_Aqua_hrono.png").touch()
    (tmp_path / "card_Aqua_hrono(shiny).png").touch()
    (tmp_path / "card_Megumin_SSR.webp").touch()

    drafts = _scan_card_folder(tmp_path)

    assert drafts == [
        CardDraft(
            name="Aqua",
            rarity_code="SSR",
            icon="card_Aqua_hrono.png",
            shiny_icon="card_Aqua_hrono(shiny).png",
        ),
        CardDraft(
            name="Megumin",
            rarity_code="SSR",
            icon="card_Megumin_SSR.webp",
            shiny_icon=None,
        ),
    ]


def test_scan_card_folder_rejects_unknown_rarity(tmp_path: Path) -> None:
    (tmp_path / "card_Aqua_unlisted.png").touch()

    with pytest.raises(ValueError, match="неизвестная редкость"):
        _scan_card_folder(tmp_path)


def test_scan_card_folder_rejects_shiny_without_base(tmp_path: Path) -> None:
    (tmp_path / "card_Aqua_C(shiny).png").touch()

    with pytest.raises(ValueError, match="нет обычного"):
        _scan_card_folder(tmp_path)


@pytest.mark.asyncio
async def test_add_cards_creates_verse_and_does_not_duplicate_cards(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'cards.db'}"
    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Verse.__table__.create)
            await connection.run_sync(Rarity.__table__.create)
            await connection.run_sync(Card.__table__.create)
        sessionmaker = async_sessionmaker(engine)
        async with sessionmaker() as session:
            session.add(Rarity(name="SSR", value=75))
            await session.commit()

        draft = CardDraft(
            name="Aqua",
            rarity_code="SSR",
            icon="card_Aqua_SSR.png",
            shiny_icon="card_Aqua_SSR(shiny).png",
        )
        first_result = await add_cards(database_url, "Konosuba", [draft])
        second_result = await add_cards(database_url, "Konosuba", [draft])

        async with sessionmaker() as session:
            verse = await session.scalar(select(Verse))
            card = await session.scalar(select(Card))

        assert first_result == (1, 0, 0, True)
        assert second_result == (0, 1, 0, False)
        assert verse is not None and verse.name == "Konosuba"
        assert card is not None
        assert card.name == "Aqua"
        assert card.value == 75
        assert card.shiny_icon == "card_Aqua_SSR(shiny).png"
    finally:
        await engine.dispose()
