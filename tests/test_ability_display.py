"""Тесты доступности умений карт и их отображения в интерфейсе."""

from animecards.backend.bot.utils.format import format_ability_status
from animecards.database.models.abilities import CardAbility
from animecards.database.models.cards import Card
from animecards.database.models.types import CardType
from animecards.schemas.pvp import CardEffectConfig, ReduceEnemyValueEffect


def make_ability(name: str = "Щит") -> CardAbility:
    return CardAbility(
        id=1,
        name=name,
        description="Описание способности.",
        effect=CardEffectConfig(root=ReduceEnemyValueEffect(chance=0.1, percent=0.1)),
    )


def make_card(
    *,
    shiny_icon: str | None = None,
    ability: CardAbility | None = None,
) -> Card:
    return Card(
        id=1,
        name="Тестовая карта",
        value=100,
        card_type=CardType.SEASONAL,
        verse_id=1,
        rarity_id=1,
        icon="icon.webp",
        shiny_icon=shiny_icon,
        droppable=True,
        ability=ability,
    )


def test_ability_available_without_shiny_version() -> None:
    """Карта без shiny-версии: умение всегда доступно."""
    card = make_card(shiny_icon=None, ability=make_ability())

    assert card.is_ability_available(False) is True
    assert card.is_ability_available(True) is True


def test_ability_available_requires_shiny_when_possible() -> None:
    """Карта с shiny-версией: умение только на shiny-экземпляре."""
    card = make_card(shiny_icon="shiny.webp", ability=make_ability())

    assert card.is_ability_available(False) is False
    assert card.is_ability_available(True) is True


def test_format_ability_status_none_without_ability() -> None:
    """Без умения строка статуса не показывается."""
    card = make_card(ability=None)

    assert format_ability_status(card, False) is None


def test_format_ability_status_active() -> None:
    """Доступное умение отображается с маркером ✨."""
    card = make_card(shiny_icon=None, ability=make_ability("Щит"))

    result = format_ability_status(card, False)

    assert result is not None
    assert "✨" in result
    assert "Щит" in result
    assert "🔒" not in result


def test_format_ability_status_locked() -> None:
    """Заблокированное умение (не-shiny экземпляр shiny-карты) — маркер 🔒."""
    card = make_card(shiny_icon="shiny.webp", ability=make_ability("Щит"))

    result = format_ability_status(card, False)

    assert result is not None
    assert "🔒" in result
    assert "Щит" in result
    assert "shiny" in result


def test_format_ability_status_active_on_shiny_instance() -> None:
    """Shiny-экземпляр shiny-карты: умение активно (✨)."""
    card = make_card(shiny_icon="shiny.webp", ability=make_ability("Щит"))

    result = format_ability_status(card, True)

    assert result is not None
    assert "✨" in result
    assert "🔒" not in result
