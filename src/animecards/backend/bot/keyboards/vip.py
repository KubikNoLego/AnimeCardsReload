from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.data.vip import BuyVipCallback
from animecards.backend.bot.utils.plural import plural


def vip_kb(prices: dict[int, int]):
    builder = InlineKeyboardBuilder()
    [
        builder.button(
            text=f"{months} {plural(months, 'месяц', 'месяца', 'месяцев')} — ⭐ {cost}",
            callback_data=BuyVipCallback(months=months).pack(),
        )
        for months, cost in prices.items()
    ]

    builder.adjust(1)

    return builder.as_markup()
