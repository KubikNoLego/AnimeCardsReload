"""Pydantic-модели наград промокодов."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class PromoRewardBase(BaseModel):
    """Базовая модель награды промокода."""

    model_config = ConfigDict(extra="forbid")


class YenReward(PromoRewardBase):
    """Награда в игровой валюте."""

    type: Literal["yen"] = "yen"

    amount: int = Field(gt=0)


class VipReward(PromoRewardBase):
    """Награда VIP в днях"""

    type: Literal["vip"] = "vip"

    days: int = Field(gt=0)


class CardReward(PromoRewardBase):
    """Награда игровой картой."""

    type: Literal["card"] = "card"

    card_id: int = Field(gt=0)


class ItemReward(PromoRewardBase):
    """Награда игровыми предметами."""

    type: Literal["item"] = "item"

    code: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0)


# Поддерживаемые типы наград.
PromoRewardItem = Annotated[
    YenReward | CardReward | ItemReward,
    Field(discriminator="type"),
]


class PromoReward(PromoRewardBase):
    """Полный набор наград одного промокода."""

    rewards: list[PromoRewardItem] = Field(min_length=1)
