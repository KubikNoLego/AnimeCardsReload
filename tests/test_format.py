from animecards.backend.bot.utils.format import (
    format_cards_to_lines,
    format_title_buffs,
)
from animecards.backend.services.gachaservice import CardResult, CardsResult
from animecards.database.models.cards import Card, Rarity
from animecards.database.models.types import CardType
from animecards.schemas.titles import TitleBuffs


def make_card(card_id: int, name: str = "Character") -> Card:
    card = Card(
        id=card_id,
        name=name,
        value=100,
        card_type=CardType.STANDARD,
        icon="card.png",
        shiny_icon=None,
        droppable=True,
    )
    card.rarity = Rarity(id=1, name="Common")
    return card


def test_format_cards_to_lines_aggregates_duplicates():
    card = make_card(1)
    cards = CardsResult(
        cards=(
            CardResult(card=card, shiny=False),
            CardResult(card=card, shiny=False),
            CardResult(card=card, shiny=True),
        )
    )

    assert format_cards_to_lines(cards) == (
        "Common Character x2\nCommon Character (✨ Shiny)"
    )


def test_format_cards_to_lines_empty():
    assert format_cards_to_lines(CardsResult()) == ""


def test_format_title_buffs_skips_zero_values():
    buffs = TitleBuffs(time_skip=1.5, yen_boost=0.2, shiny_boost=0.1)

    text = format_title_buffs(buffs)

    assert "1.5 мин." in text
    assert "20%" in text
    assert "10%" in text
    assert "удаче" not in text


def test_format_title_buffs_empty():
    assert format_title_buffs(TitleBuffs()) == "Нет активных бонусов"
