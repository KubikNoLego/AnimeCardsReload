from aiogram.utils.keyboard import InlineKeyboardBuilder

from animecards.backend.bot.keyboards.base import back
from animecards.backend.bot.keyboards.data.shop import DailyShopBuy
from animecards.database.models import Item


def shop_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="📅 Ежедневный магазин", callback_data="daily_shop")
    builder.button(text="🏆 Титулы", callback_data="title_shop")
    builder.button(text="💎 VIP", callback_data="vip_shop")

    builder.adjust(1)

    return builder.as_markup()


def daily_shop_kb(items: list[tuple[Item, bool]]):
    builder = InlineKeyboardBuilder()
    for item, purchased in items:
        name = item.name
        if len(name) > 20:
            name = f"{name[:20]}…"
        if not purchased:
            builder.button(
                text=f"🛒 {name} — {item.price} ¥",
                callback_data=DailyShopBuy(item_id = item.id)
            )
        else:
            builder.button(
                text=f"✅ {name}",
                callback_data="pass"
            )


    builder.attach(InlineKeyboardBuilder.from_markup(back("shop_menu")))
    builder.adjust(1)
    return builder.as_markup()