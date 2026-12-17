"""Боевой движок PvP-матчей: раунды, умения, результаты.

Чистая логика без обращения к БД: движок принимает снимки карт и
конфигурации умений, а результаты возвращает в готовом для сохранения
виде. Генератор случайных чисел внедряется через конструктор, что
позволяет детерминированно тестировать боевую логику.
"""

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from animecards.schemas.pvp import (
    DECK_WIDE_EFFECT_TYPES,
    CardEffectConfig,
    PvPCardSnapshot,
    PvPDeckSnapshot,
    ReduceEnemyValueEffect,
    RoundEffect,
)


@dataclass(slots=True)
class Combatant:
    """Участник раунда: снимок карты слота и умение карты (если есть).

    ``snapshot is None`` означает пустой слот: умение не проверяется
    и не активируется, искусственная боевая стоимость не присваивается.

    ``deck_multiplier`` — множитель стоимости от сработавших умений
    уровня колоды (например, «все карты колоды +5%»); применяется к
    исходной стоимости карты до применения эффектов умений карты.
    """

    player: int
    snapshot: PvPCardSnapshot | None
    effect: CardEffectConfig | None = None
    deck_multiplier: float = 1.0


@dataclass(slots=True)
class RoundResult:
    """Итог одного раунда: снимки карт, победитель и журнал эффектов."""

    rarity_id: int
    rarity_name: str
    player1: PvPCardSnapshot | None
    player2: PvPCardSnapshot | None
    winner_player: int | None
    effects: list[RoundEffect]


def compute_match_score(results: Sequence[RoundResult]) -> tuple[int, int]:
    """Счёт матча по количеству выигранных раундов (ничейные раунды не учитываются)."""
    score1 = sum(1 for result in results if result.winner_player == 1)
    score2 = sum(1 for result in results if result.winner_player == 2)
    return score1, score2


def _reduce_enemy_value(effect: ReduceEnemyValueEffect, value: int) -> int:
    return round(value * (1 - effect.percent))


def is_deck_wide_effect(effect: CardEffectConfig | None) -> bool:
    """Эффект уровня колоды применяется ко всей колоде, а не к карте в раунде."""
    return effect is not None and effect.root.type in DECK_WIDE_EFFECT_TYPES


#: Реестр обработчиков эффектов умений. Новый тип умения добавляется
#: новой pydantic-моделью эффекта и записью сюда — боевой движок
#: переписывать не нужно.
_EFFECT_RESOLVERS: dict[str, Callable[..., int]] = {
    "reduce_enemy_value": _reduce_enemy_value,
}


def apply_effect(effect: CardEffectConfig, target_value: int) -> int:
    """Применяет сработавший эффект к текущей боевой стоимости цели."""
    raw = effect.root

    resolver = _EFFECT_RESOLVERS.get(raw.type)
    if resolver is None:
        raise ValueError(f"Неизвестный тип эффекта умения: {raw.type!r}")

    return resolver(raw, target_value)


class BattleEngine:
    """Симуляция раундов и матча между двумя колодами."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()

    def _roll(self, side: Combatant) -> tuple[bool, float] | None:
        """Независимая проверка вероятности срабатывания умения карты.

        Возвращает ``(сработало?, roll)`` или ``None``, если у карты нет
        умения (проверка не выполняется).
        """
        if side.snapshot is None or side.effect is None:
            return None

        roll = self._rng.random()
        return roll < side.effect.root.chance, roll

    @staticmethod
    def _apply_ability(
        side: Combatant,
        snapshot: PvPCardSnapshot,
        roll: tuple[bool, float],
        owner_player: Literal[1, 2],
        target_player: Literal[1, 2],
        target_value: int,
    ) -> tuple[int, RoundEffect]:
        """Применяет умение карты к боевой стоимости цели и пишет журнал.

        Возвращает ``(новая стоимость цели, запись журнала)``. Метод
        вызывается последовательно для обеих карт: порядок вызовов
        задаёт порядок применения эффектов, поэтому каждый эффект видит
        стоимость цели после предыдущих изменений.
        """
        triggered, roll_value = roll

        if triggered and side.effect is not None:
            new_value = apply_effect(side.effect, target_value)
            return new_value, RoundEffect(
                ability_id=snapshot.ability_id or 0,
                ability_name=snapshot.ability_name or "",
                owner_player=owner_player,
                target_player=target_player,
                triggered=True,
                roll=roll_value,
                value_before=target_value,
                value_after=new_value,
            )

        return target_value, RoundEffect(
            ability_id=snapshot.ability_id or 0,
            ability_name=snapshot.ability_name or "",
            owner_player=owner_player,
            target_player=target_player,
            triggered=False,
            roll=roll_value,
        )

    def simulate_round(
        self,
        rarity_id: int,
        rarity_name: str,
        side1: Combatant,
        side2: Combatant,
    ) -> RoundResult:
        """Симулирует один раунд: сравнение слотов одинаковой редкости."""
        snapshot1 = side1.snapshot.model_copy(deep=True) if side1.snapshot else None
        snapshot2 = side2.snapshot.model_copy(deep=True) if side2.snapshot else None

        effects: list[RoundEffect] = []

        if snapshot1 is None and snapshot2 is None:
            return RoundResult(
                rarity_id=rarity_id,
                rarity_name=rarity_name,
                player1=None,
                player2=None,
                winner_player=None,
                effects=effects,
            )

        if snapshot2 is None:
            # Пустой слот не получает искусственную боевую стоимость;
            # карта выигрывает автоматически. Буст колоды отражается
            # в стоимости карты.
            snapshot1.final_value = round(snapshot1.base_value * side1.deck_multiplier)
            return RoundResult(
                rarity_id=rarity_id,
                rarity_name=rarity_name,
                player1=snapshot1,
                player2=None,
                winner_player=1,
                effects=effects,
            )

        if snapshot1 is None:
            snapshot2.final_value = round(snapshot2.base_value * side2.deck_multiplier)
            return RoundResult(
                rarity_id=rarity_id,
                rarity_name=rarity_name,
                player1=None,
                player2=snapshot2,
                winner_player=2,
                effects=effects,
            )

        # Буст уровня колоды применяется к исходной стоимости карты до
        # применения умений самой карты.
        value1 = round(snapshot1.base_value * side1.deck_multiplier)
        value2 = round(snapshot2.base_value * side2.deck_multiplier)

        # Независимые проверки вероятностей для обеих карт.
        roll1 = self._roll(side1)
        roll2 = self._roll(side2)

        # Последовательное применение сработавших эффектов: сначала умение
        # карты первого игрока, затем второго. Каждый эффект изменяет
        # текущую боевую стоимость цели после предыдущих изменений.
        if roll1 is not None:
            value2, record = self._apply_ability(
                side1,
                snapshot1,
                roll1,
                owner_player=1,
                target_player=2,
                target_value=value2,
            )
            effects.append(record)

        if roll2 is not None:
            value1, record = self._apply_ability(
                side2,
                snapshot2,
                roll2,
                owner_player=2,
                target_player=1,
                target_value=value1,
            )
            effects.append(record)

        snapshot1.final_value = value1
        snapshot2.final_value = value2

        if value1 > value2:
            winner = 1
        elif value2 > value1:
            winner = 2
        else:
            winner = None

        return RoundResult(
            rarity_id=rarity_id,
            rarity_name=rarity_name,
            player1=snapshot1,
            player2=snapshot2,
            winner_player=winner,
            effects=effects,
        )

    def _resolve_deck_effects(
        self,
        deck: PvPDeckSnapshot,
        effects: dict[int, CardEffectConfig],
        player: Literal[1, 2],
    ) -> tuple[float, list[tuple[int, RoundEffect]]]:
        """Проверяет умения уровня колоды один раз на матч.

        Возвращает общий множитель стоимости колоды и записи для журнала
        (rarity_id карты-владельца, запись эффекта) — по одной на умение.
        """
        multiplier = 1.0
        records: list[tuple[int, RoundEffect]] = []

        for card in deck.cards:
            effect = effects.get(card.card_id)
            if not is_deck_wide_effect(effect):
                continue

            roll = self._rng.random()
            triggered = roll < effect.root.chance
            percent = effect.root.percent

            if triggered:
                multiplier *= 1 + percent

            records.append(
                (
                    card.rarity_id,
                    RoundEffect(
                        ability_id=card.ability_id or 0,
                        ability_name=card.ability_name or "",
                        owner_player=player,
                        target_player=player,
                        triggered=triggered,
                        roll=roll,
                        value_before=card.base_value if triggered else None,
                        value_after=(
                            round(card.base_value * (1 + percent))
                            if triggered
                            else None
                        ),
                    ),
                )
            )

        return multiplier, records

    @staticmethod
    def _per_card_effect(
        effects: dict[int, CardEffectConfig],
        snapshot: PvPCardSnapshot | None,
    ) -> CardEffectConfig | None:
        """Эффект карты для раунда; умения уровня колоды исключаются."""
        if snapshot is None:
            return None

        effect = effects.get(snapshot.card_id)
        return None if is_deck_wide_effect(effect) else effect

    @staticmethod
    def _attach_deck_records(
        results: list[RoundResult],
        records: list[tuple[int, RoundEffect]],
    ) -> None:
        """Добавляет записи умений уровня колоды в раунд карты-владельца."""
        for rarity_id, record in records:
            for result in results:
                if result.rarity_id == rarity_id:
                    result.effects.append(record)
                    break

    def simulate_match(
        self,
        deck1: PvPDeckSnapshot,
        deck2: PvPDeckSnapshot,
        rarities: Sequence[tuple[int, str]],
        effects1: dict[int, CardEffectConfig] | None = None,
        effects2: dict[int, CardEffectConfig] | None = None,
    ) -> list[RoundResult]:
        """Симулирует полный матч: по раунду на каждую редкость.

        ``rarities`` задаёт порядок раундов (пары ``(rarity_id, имя)``).
        ``effectsN`` — конфигурации умений по ``card_id`` карт колоды.
        Умения уровня колоды проверяются один раз до раундов и действуют
        на все карты колоды владельца в течение всего матча.
        """
        effects1 = effects1 or {}
        effects2 = effects2 or {}

        multiplier1, deck_records1 = self._resolve_deck_effects(
            deck1, effects1, player=1
        )
        multiplier2, deck_records2 = self._resolve_deck_effects(
            deck2, effects2, player=2
        )

        results: list[RoundResult] = []

        for rarity_id, rarity_name in rarities:
            snapshot1 = deck1.card_for_rarity(rarity_id)
            snapshot2 = deck2.card_for_rarity(rarity_id)

            side1 = Combatant(
                player=1,
                snapshot=snapshot1,
                effect=self._per_card_effect(effects1, snapshot1),
                deck_multiplier=multiplier1,
            )
            side2 = Combatant(
                player=2,
                snapshot=snapshot2,
                effect=self._per_card_effect(effects2, snapshot2),
                deck_multiplier=multiplier2,
            )

            results.append(
                self.simulate_round(
                    rarity_id,
                    rarity_name,
                    side1,
                    side2,
                )
            )

        self._attach_deck_records(results, deck_records1)
        self._attach_deck_records(results, deck_records2)

        return results
