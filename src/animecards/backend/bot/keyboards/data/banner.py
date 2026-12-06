from aiogram.filters.callback_data import CallbackData


class BannerData(CallbackData, prefix="banner"):
    id: int


class BannerOpenData(CallbackData, prefix="banner_open"):
    id: int
    amount: int
