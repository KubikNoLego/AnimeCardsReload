"""Перечисления, которые хранятся в базе данных."""

from enum import Enum


class CardType(Enum):
    """Тип карты."""

    STANDARD = "Стандартная"
    SEASONAL = "Сезонная"
