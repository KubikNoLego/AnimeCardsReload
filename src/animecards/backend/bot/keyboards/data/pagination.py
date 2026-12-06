from typing import Literal

from aiogram.filters.callback_data import CallbackData


class PaginationSelectCallback(CallbackData, prefix="invselect"):
    category: Literal["titles"]
    page: int = 0


class PaginationCallback(CallbackData, prefix="inv"):
    category: Literal["usercards", "titles", "items"]
    step: int


class SortCallback(CallbackData, prefix="invsort"):
    category: Literal["usercards", "titles", "items"]


class PaginationSortCallback(CallbackData, prefix="sort"):
    category: Literal["usercards", "titles", "items"]
    field: Literal["rarity", "verse"]
    page: int = 0


class PaginationSortChangeCallback(CallbackData, prefix="invsortchange"):
    category: Literal["usercards", "titles", "items"]
    field: Literal["sort_by", "sort_order", "rarity", "verse"]
    value: str


class PaginationResetCallback(CallbackData, prefix="sort_reset"):
    category: Literal["usercards", "titles", "items"]
