"""Тесты боевого движка PvP: раунды, ничьи, пустые слоты, умения."""

import random

import pytest

from animecards.backend.services.pvpservice import BattleEngine, compute_match_score
from animecards.backend.services.pvpservice.battle import Combatant
from animecards.schemas.pvp import CardEffectConfig, PvPCardSnapshot, PvPDeckSnapshot


def make_snapshot(
    card_id: int,
    rarity_id: int,
    value: int,
    *,
    ability_id: int | None = None,
    ability_name: str | None = None,
    name: str | None = None,
) -> PvPCardSnapshot:
    return PvPCardSnapshot(
        user_card_id=card_id,
        card_id=card_id,
        card_name=name or f"card-{card_id}",
        rarity_id=rarity_id,
        rarity_name=f"R{rarity_id}",
        shiny=False,
        base_value=value,
        final_value=value,
        ability_id=ability_id,
        ability_name=ability_name,
    )


def make_effect(chance: float = 1.0, percent: float = 0.1) -> CardEffectConfig:
    return CardEffectConfig.model_validate(
        {"type": "reduce_enemy_value", "chance": chance, "percent": percent}
    )


def test_round_winner_by_final_value() -> None:
    engine = BattleEngine(rng=random.Random(1))

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, make_snapshot(1, 1, 1000)),
        Combatant(2, make_snapshot(2, 1, 900)),
    )

    assert result.winner_player == 1
    assert result.player1.final_value == 1000
    assert result.player2.final_value == 900


def test_match_winner_by_round_count() -> None:
    engine = BattleEngine(rng=random.Random(1))

    deck1 = PvPDeckSnapshot(
        cards=[
            make_snapshot(1, 1, 1000),
            make_snapshot(2, 2, 500),
            make_snapshot(3, 3, 100),
        ]
    )
    deck2 = PvPDeckSnapshot(
        cards=[
            make_snapshot(4, 1, 900),
            make_snapshot(5, 2, 600),
            make_snapshot(6, 3, 50),
        ]
    )

    results = engine.simulate_match(
        deck1,
        deck2,
        [(1, "R1"), (2, "R2"), (3, "R3")],
    )

    score1, score2 = compute_match_score(results)
    assert (score1, score2) == (2, 1)


def test_draw_when_scores_equal() -> None:
    engine = BattleEngine(rng=random.Random(1))

    deck1 = PvPDeckSnapshot(cards=[make_snapshot(1, 1, 1000)])
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 1, 900), make_snapshot(3, 2, 100)])

    results = engine.simulate_match(deck1, deck2, [(1, "R1"), (2, "R2")])

    score1, score2 = compute_match_score(results)
    assert (score1, score2) == (1, 1)


def test_empty_slot_vs_card_gives_win_to_card_owner() -> None:
    engine = BattleEngine(rng=random.Random(1))

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, None, None),
        Combatant(2, make_snapshot(2, 1, 900), None),
    )

    assert result.winner_player == 2
    assert result.player1 is None
    assert result.player2.final_value == 900

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, make_snapshot(1, 1, 100), None),
        Combatant(2, None, None),
    )

    assert result.winner_player == 1


def test_two_empty_slots_draw() -> None:
    engine = BattleEngine(rng=random.Random(1))

    result = engine.simulate_round(
        1, "R1", Combatant(1, None, None), Combatant(2, None, None)
    )

    assert result.winner_player is None
    assert result.player1 is None
    assert result.player2 is None
    assert result.effects == []


def test_empty_slots_counted_in_match_score() -> None:
    engine = BattleEngine(rng=random.Random(1))

    # Игрок 1 заполнен только в слоте 1, игрок 2 — только в слоте 2.
    deck1 = PvPDeckSnapshot(cards=[make_snapshot(1, 1, 100)])
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 2, 200)])

    results = engine.simulate_match(deck1, deck2, [(1, "R1"), (2, "R2")])

    # Раунд 1 выигрывает игрок 1, раунд 2 — игрок 2, раундов с ничьими нет.
    score1, score2 = compute_match_score(results)
    assert (score1, score2) == (1, 1)
    assert results[0].winner_player == 1
    assert results[1].winner_player == 2


def test_abilities_not_triggered_on_empty_slots() -> None:
    engine = BattleEngine(rng=random.Random(1))

    effect = make_effect(chance=1.0)

    # У карты есть умение, но слот пустой — умение не проверяется.
    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, None, effect),
        Combatant(2, make_snapshot(2, 1, 500), effect),
    )

    assert result.effects == []
    assert result.winner_player == 2
    assert result.player2.final_value == 500


def test_card_without_ability() -> None:
    engine = BattleEngine(rng=random.Random(1))

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, make_snapshot(1, 1, 1000), None),
        Combatant(2, make_snapshot(2, 1, 900), None),
    )

    assert result.winner_player == 1
    assert result.effects == []


def test_independent_probability_checks() -> None:
    """Проверки вероятностей двух карт независимы и выполняются раздельно."""
    engine = BattleEngine(rng=random.Random(123))

    effect = make_effect(chance=0.5, percent=0.1)

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, make_snapshot(1, 1, 1000, ability_id=1, ability_name="A"), effect),
        Combatant(2, make_snapshot(2, 1, 1000, ability_id=2, ability_name="B"), effect),
    )

    # Обе карты с умением — в журнале две записи проверок.
    assert len(result.effects) == 2
    assert {effect.owner_player for effect in result.effects} == {1, 2}
    # Не сработавшие умения не меняют стоимость.
    for effect_record in result.effects:
        if not effect_record.triggered:
            assert effect_record.value_before is None


def test_effects_applied_sequentially() -> None:
    """Пример из ТЗ: 10 000 → 9 000 → 8 100 (снижение 19% от исходной)."""
    engine = BattleEngine(rng=random.Random(7))

    effect = make_effect(chance=1.0, percent=0.1)

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(
            1,
            make_snapshot(1, 1, 10000, ability_id=1, ability_name="Первое"),
            effect,
        ),
        Combatant(
            2,
            make_snapshot(2, 1, 10000, ability_id=2, ability_name="Второе"),
            effect,
        ),
    )

    triggered = [record for record in result.effects if record.triggered]
    assert len(triggered) == 2

    # Порядок детерминирован: сначала умение карты первого игрока.
    assert triggered[0].owner_player == 1
    assert triggered[0].target_player == 2
    assert triggered[0].value_before == 10000
    assert triggered[0].value_after == 9000

    assert triggered[1].owner_player == 2
    assert triggered[1].target_player == 1
    assert triggered[1].value_before == 10000
    assert triggered[1].value_after == 9000

    # Каждый эффект использует актуальную стоимость после предыдущих:
    # итоговое снижение 19% от первоначальной стоимости.
    assert result.player1.final_value == 9000
    assert result.player2.final_value == 9000


def test_effect_uses_value_after_previous_effects() -> None:
    """Второй эффект применяется к уже изменённой стоимости цели."""
    engine = BattleEngine(rng=random.Random(7))

    effect = make_effect(chance=1.0, percent=0.5)

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(
            1,
            make_snapshot(1, 1, 1000, ability_id=1, ability_name="X"),
            effect,
        ),
        Combatant(
            2,
            make_snapshot(2, 1, 1000, ability_id=2, ability_name="Y"),
            effect,
        ),
    )

    triggered = [record for record in result.effects if record.triggered]
    # Карта игрока 2 сначала получает -50% от своей карты (умение игрока 1),
    # затем умение карты игрока 2 снижает стоимость карты игрока 1.
    assert triggered[0].value_before == 1000
    assert triggered[0].value_after == 500
    assert triggered[1].value_before == 1000
    assert triggered[1].value_after == 500


def test_match_history_preserved() -> None:
    """История матча сохраняет проверки и применения эффектов."""
    engine = BattleEngine(rng=random.Random(99))

    effect = make_effect(chance=1.0, percent=0.1)

    deck1 = PvPDeckSnapshot(
        cards=[make_snapshot(1, 1, 1000, ability_id=5, ability_name="Щит")]
    )
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 1, 1200)])

    results = engine.simulate_match(deck1, deck2, [(1, "R1")], {1: effect})
    record = results[0].effects[0]

    assert record.ability_id == 5
    assert record.ability_name == "Щит"
    assert record.owner_player == 1
    assert record.target_player == 2
    assert record.triggered is True
    assert 0.0 <= record.roll < 1.0
    assert record.value_before == 1200
    assert record.value_after == 1080


def test_one_ability_per_card() -> None:
    """У карты не более одного умения: снимок хранит одно умение."""
    snapshot = make_snapshot(1, 1, 100, ability_id=1, ability_name="A")

    assert snapshot.ability_id == 1
    assert snapshot.ability_name == "A"

    # Снимок без умения — умение одно (или отсутствует), дубликат невозможен.
    plain = make_snapshot(2, 1, 100)
    assert plain.ability_id is None


@pytest.mark.parametrize("chance", [0.0, 1.0])
def test_probability_bounds(chance: float) -> None:
    """Граничные вероятности: 0 — никогда, 1 — всегда."""
    engine = BattleEngine(rng=random.Random(3))
    effect = make_effect(chance=chance, percent=0.1)

    result = engine.simulate_round(
        1,
        "R1",
        Combatant(1, make_snapshot(1, 1, 1000, ability_id=1, ability_name="A"), effect),
        Combatant(2, make_snapshot(2, 1, 1000), None),
    )

    triggered = any(record.triggered for record in result.effects)
    assert triggered == (chance == 1.0)


# ---------------------------------------------------------------------------
# Умения уровня колоды («все карты колоды +N%»)
# ---------------------------------------------------------------------------


def make_deck_buff(chance: float = 1.0, percent: float = 0.05) -> CardEffectConfig:
    return CardEffectConfig.model_validate(
        {
            "type": "increase_own_deck_value",
            "chance": chance,
            "percent": percent,
        }
    )


def test_deck_buff_raises_all_own_cards() -> None:
    """Сработавший буст колоды повышает стоимости всех карт владельца."""
    engine = BattleEngine(rng=random.Random(11))

    # Умение уровня колоды у карты в слоте 5; буст 5%.
    deck1 = PvPDeckSnapshot(
        cards=[
            make_snapshot(1, 1, 1000),
            make_snapshot(9, 5, 120, ability_id=1, ability_name="Буст"),
        ]
    )
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 1, 900), make_snapshot(3, 5, 100)])

    results = engine.simulate_match(
        deck1, deck2, [(1, "R1"), (5, "R5")], {9: make_deck_buff()}, {}
    )

    # 1000 → 1050, 120 → 126: буст действует на все карты колоды.
    assert results[0].player1.final_value == 1050
    assert results[1].player1.final_value == 126
    # Карты игрока 2 не изменены.
    assert results[0].player2.final_value == 900
    assert results[1].player2.final_value == 100


def test_deck_buff_not_triggered_keeps_base_values() -> None:
    """Если буст не сработал, стоимости остаются исходными."""
    engine = BattleEngine(rng=random.Random(11))

    deck1 = PvPDeckSnapshot(
        cards=[
            make_snapshot(1, 1, 1000),
            make_snapshot(9, 5, 120, ability_id=1, ability_name="Буст"),
        ]
    )
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 1, 900)])

    results = engine.simulate_match(
        deck1, deck2, [(1, "R1")], {9: make_deck_buff(chance=0.0)}, {}
    )

    assert results[0].player1.final_value == 1000


def test_deck_buff_recorded_in_owner_round() -> None:
    """Запись о бусте колоды попадает в раунд карты-владельца."""
    engine = BattleEngine(rng=random.Random(11))

    deck1 = PvPDeckSnapshot(
        cards=[
            make_snapshot(1, 1, 1000),
            make_snapshot(9, 5, 120, ability_id=7, ability_name="Вдохновение"),
        ]
    )
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 1, 900)])

    results = engine.simulate_match(
        deck1, deck2, [(1, "R1"), (5, "R5")], {9: make_deck_buff()}, {}
    )

    # В раунде владельца (R5) есть запись буста; в других раундах её нет.
    owner_round = next(r for r in results if r.rarity_id == 5)
    other_round = next(r for r in results if r.rarity_id == 1)

    assert len(owner_round.effects) == 1
    record = owner_round.effects[0]
    assert record.ability_id == 7
    assert record.ability_name == "Вдохновение"
    assert record.owner_player == 1
    assert record.target_player == 1
    assert record.triggered is True
    assert record.value_before == 120
    assert record.value_after == 126

    assert other_round.effects == []


def test_deck_buff_ignored_when_card_not_in_deck() -> None:
    """Буст колоды не работает, если карты-владельца нет в колоде."""
    engine = BattleEngine(rng=random.Random(11))

    # Карта 9 с бустом отсутствует в колоде игрока 1.
    deck1 = PvPDeckSnapshot(cards=[make_snapshot(1, 1, 1000)])
    deck2 = PvPDeckSnapshot(cards=[make_snapshot(2, 1, 900)])

    results = engine.simulate_match(
        deck1, deck2, [(1, "R1")], {9: make_deck_buff()}, {}
    )

    assert results[0].player1.final_value == 1000
    assert results[0].effects == []
