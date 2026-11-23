from typing import Literal

from aiogram.filters.callback_data import CallbackData


class BuyVipCallback(CallbackData, prefix="buy_vip"):
    months: int
