"""Конфигурация и итоговые сводки сезонных наград PvP."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator


class YenReward(BaseModel):
    """Награда в йенах."""

    type: Literal["yen"] = "yen"

    amount: int = Field(gt=0)


class CardReward(BaseModel):
    """Награда картой.

    ``yen_equivalent`` — заранее определённая денежная эквивалентность
    карты; используется при разделе призового фонда между игроками,
    делящими место (вместо самой карты).
    """

    type: Literal["card"] = "card"

    card_id: int = Field(gt=0)
    yen_equivalent: int = Field(gt=0)


class ItemReward(BaseModel):
    """Награда предметами по коду."""

    type: Literal["item"] = "item"

    code: str
    amount: int = Field(gt=0)

    #: Денежная эквивалентность для раздела фонда (опционально).
    yen_equivalent: int | None = Field(default=None, ge=0)


# Объединение наград; новый тип награды добавляется новой моделью
# с уникальным ``type`` — механика рейтинга не меняется.
SeasonRewardItem = Annotated[
    YenReward | CardReward | ItemReward,
    Field(discriminator="type"),
]


class RewardTier(BaseModel):
    """Награды за диапазон мест (включая границу)."""

    first_place: int = Field(ge=1)
    last_place: int = Field(ge=1)

    rewards: list[SeasonRewardItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_range(self) -> RewardTier:
        if self.last_place < self.first_place:
            raise ValueError("last_place должен быть не меньше first_place")
        return self


class ConsolationReward(BaseModel):
    """Утешительная награда для мест ниже наградных порогов.

    Выдаётся только игрокам с минимум ``min_wins`` победами за сезон.
    """

    min_wins: int = Field(ge=0, default=10)

    rewards: list[SeasonRewardItem] = Field(default_factory=list)


def reward_yen_value(reward: SeasonRewardItem) -> int:
    """Денежная стоимость награды для расчётов призового фонда.

    Йены считаются как есть, карты и предметы — через свою
    денежную эквивалентность (без неё contribution равен 0).
    """
    match reward:
        case YenReward():
            return reward.amount
        case CardReward():
            return reward.yen_equivalent
        case ItemReward():
            return reward.yen_equivalent or 0
    raise ValueError(f"Неизвестный тип награды: {reward!r}")


class RewardCardSnapshot(BaseModel):
    """Снимок выданной карты в сводке награды."""

    card_id: int
    card_name: str


class RewardItemSnapshot(BaseModel):
    """Снимок выданного предмета в сводке награды."""

    code: str
    amount: int


class SeasonRewardSummary(BaseModel):
    """Итог наград игрока по завершении сезона (фиксируется в БД)."""

    yen: int = 0
    cards: list[RewardCardSnapshot] = Field(default_factory=list)
    items: list[RewardItemSnapshot] = Field(default_factory=list)
