from aiogram.filters.callback_data import CallbackData


class TitlePage(CallbackData, prefix="title_page"):
    page: int


class TitleSelect(CallbackData, prefix="title_select"):
    title_id: int
