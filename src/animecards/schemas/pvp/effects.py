"""Эффекты умений карт и журнал их применения в раундах PvP."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, RootModel, model_validator


class ReduceEnemyValueEffect(BaseModel):
    """Уменьшает боевую стоимость карты противника на процент.

    ``chance`` — вероятность срабатывания умения (проверяется независимо
    для каждой карты в каждом раунде), ``percent`` — величина снижения.
    """

    type: Literal["reduce_enemy_value"] = "reduce_enemy_value"

    chance: float = Field(ge=0.0, le=1.0)
    percent: float = Field(ge=0.0, le=1.0)


class IncreaseOwnDeckValueEffect(BaseModel):
    """Повышает боевую стоимость **всех** карт колоды владельца на процент.

    Эффект уровня колоды: срабатывает с вероятностью ``chance`` (одна
    проверка на матч) и при срабатывании усиливает боевые стоимости всех
    карт колоды владельца на ``percent`` на весь матч. Реальные стоимости
    карт в коллекции не изменяются.
    """

    type: Literal["increase_own_deck_value"] = "increase_own_deck_value"

    chance: float = Field(ge=0.0, le=1.0)
    percent: float = Field(ge=0.0, le=1.0)


#: Эффекты уровня колоды: применяются ко всей колоде владельца, а не к
#: отдельной карте в раунде. Проверяются один раз на матч.
DECK_WIDE_EFFECT_TYPES: frozenset[str] = frozenset({"increase_own_deck_value"})


# Объединение эффектов умений. Новый тип умения добавляется как новая
# модель с уникальным ``type`` — боевой слой расширяется без переписывания.
PvPCardEffect = Annotated[
    ReduceEnemyValueEffect | IncreaseOwnDeckValueEffect,
    Field(discriminator="type"),
]


class CardEffectConfig(RootModel[PvPCardEffect]):
    """Обёртка эффекта умения карты для хранения в БД (JSON)."""

    root: PvPCardEffect


class RoundEffect(BaseModel):
    """Запись о проверке/применении умения в раунде матча.

    Сохраняет результат независимой проверки вероятности (``roll`` и
    ``triggered``), а для сработавших эффектов — промежуточные и итоговые
    боевые стоимости цели.
    """

    ability_id: int
    ability_name: str

    #: Игрок (1 или 2), чья карта владеет умением.
    owner_player: Literal[1, 2]
    #: Игрок (1 или 2), чья карта является целью эффекта.
    target_player: Literal[1, 2]

    triggered: bool
    roll: float

    value_before: int | None = None
    value_after: int | None = None


class RoundEffectLog(BaseModel):
    """Обёртка журнала эффектов раунда для хранения в БД (JSON)."""

    effects: list[RoundEffect] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_log(self) -> RoundEffectLog:
        for effect in self.effects:
            if effect.triggered and (
                effect.value_before is None or effect.value_after is None
            ):
                raise ValueError(
                    f"Сработавший эффект ability_id={effect.ability_id} "
                    "должен содержать value_before и value_after"
                )
        return self
