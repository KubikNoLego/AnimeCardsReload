from aiogram.filters.callback_data import CallbackData


class DailyShopBuy(CallbackData, prefix="daily_buy"):
    item_id: int
