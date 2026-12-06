from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.banner import BannerData, BannerOpenData
from animecards.database.models.banners import Banner


def banners_kb(banners: list[Banner]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    [
        builder.button(text=banner.name, callback_data=BannerData(id=banner.id))
        for banner in banners
    ]

    return builder.as_markup()


def open_banner(banner_id: int, *amounts: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for amount in amounts:
        if amount <= 0:
            raise ValueError("Количество должно быть больше 0")
        builder.button(
            text=f"Открыть {amount}x",
            callback_data=BannerOpenData(id=banner_id, amount=amount),
        )

    if amounts:
        builder.adjust(len(amounts))

    return builder.as_markup()


def reopen_banner(banner_id: int, amount: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"🔃 x{amount}", callback_data=BannerOpenData(id=banner_id, amount=amount)
    )
    builder.attach(InlineKeyboardBuilder.from_markup(back(BannerData(id=banner_id))))

    return builder.as_markup()
