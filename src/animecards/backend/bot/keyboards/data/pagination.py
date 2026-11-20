from typing import Literal

from aiogram.filters.callback_data import CallbackData


class PaginationCallback(CallbackData, prefix="inv"):
    category: Literal["usercards", "titles", "items"]
    step: int

class PaginationSortCallback(CallbackData, prefix="invsort"):
    category: Literal["usercards", "titles", "items"]

class PaginationSortChangeCallback(CallbackData, prefix="invsortchange"):
    category: Literal["usercards", "titles", "items"]
    field: Literal["sort_by", "sort_order"]
    value: str