"""Pydantic-схемы титулов игроков."""

from pydantic import BaseModel


class TitleBuffs(BaseModel):
    """Постоянные бонусы титула игрока.

    Все поля по умолчанию равны ``0.0`` (бонус отсутствует). ``time_skip``
    — сокращение времени открытия в минутах; ``yen_boost``, ``luck_boost``
    и ``shiny_boost`` — множители бонусов долей (``0.2`` = +20 %).
    Отрицательные значения допустимы (штраф).
    """

    time_skip: float = 0.0
    yen_boost: float = 0.0
    luck_boost: float = 0.0
    shiny_boost: float = 0.0


__all__ = ["TitleBuffs"]
