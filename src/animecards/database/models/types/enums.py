"""Перечисления, которые хранятся в базе данных."""

from enum import Enum


class CardType(Enum):
    """Тип карты."""

    STANDARD = "Стандартная"
    SEASONAL = "Сезонная"


class PvpMatchStatus(Enum):
    """Состояние PvP-матча."""

    IN_PROGRESS = "В процессе"
    COMPLETED = "Завершён"
