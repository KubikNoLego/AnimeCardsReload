from typing import Literal

from aiogram.filters.callback_data import CallbackData

# Категория валидируется по реестру целей пагинации
# (animecards.backend.bot.pagination), поэтому здесь используется str,
# а не Literal: новая цель не требует правки этих классов.


class PaginationSelectCallback(CallbackData, prefix="invselect"):
    category: str
    page: int = 0


class PaginationCallback(CallbackData, prefix="inv"):
    category: str
    step: int


class SortCallback(CallbackData, prefix="invsort"):
    category: str


class PaginationSortCallback(CallbackData, prefix="sort"):
    category: str
    field: Literal["rarity", "verse"]
    page: int = 0


class PaginationSortChangeCallback(CallbackData, prefix="invsortchange"):
    category: str
    field: Literal["sort_by", "sort_order", "rarity", "verse", "shiny"]
    value: str


class PaginationResetCallback(CallbackData, prefix="sort_reset"):
    category: str


class SeasonalCardSelectCallback(CallbackData, prefix="seasonalsel"):
    """Выбор карты, отображённой на текущей странице сезонных карт.

    Кнопка рисуется над пагинацией (``SeasonalCardsTarget.select_button``);
    ``page`` — номер отображаемой страницы (по одной карте на страницу).
    Логика выбора — в ``animecards.backend.bot.handlers.pvp``.
    """

    page: int = 0
