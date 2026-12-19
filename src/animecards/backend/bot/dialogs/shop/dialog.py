import operator

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.kbd import Back, Button, Column, Next, Row, Select, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from animecards.backend.bot.messages import shop

from .getter import (
    get_daily_shop_data,
    get_title_data,
    get_title_result_data,
    get_vip_data,
)
from .handlers import on_daily_item_click, on_open_title, on_vip_purchase
from .states import ShopSG

main_window = Window(
    Const(shop.SHOP),
    SwitchTo(Const("🛒 Ежедневный магазин"), id="open_daily", state=ShopSG.daily),
    SwitchTo(Const("🏅 Магазин титулов"), id="open_titles", state=ShopSG.titles),
    SwitchTo(Const("⭐️ VIP"), id="open_vip", state=ShopSG.vip),
    state=ShopSG.main,
)

daily_window = Window(
    Format(
        "🛍 Ежедневный магазин\n\n"
        "💰 Твой баланс: {balance} ¥\n\n"
        "Доступные товары:\n"
        "{items_text}"
    ),
    Column(
        Select(
            Format("{item[button_text]}"),
            id="daily_items",
            item_id_getter=operator.itemgetter("id"),
            items="items",
            type_factory=int,
            on_click=on_daily_item_click,
        )
    ),
    SwitchTo(Const("⬅️ Назад"), id="back_to_main", state=ShopSG.main),
    state=ShopSG.daily,
    getter=get_daily_shop_data,
)


title_window = Window(
    Format(shop.TITLES),
    Button(
        Const("🎲 Открыть титул"),
        id="open_title",
        on_click=on_open_title,
    ),
    SwitchTo(Const("⬅️ Назад"), id="back_to_main", state=ShopSG.main),
    getter=get_title_data,
    state=ShopSG.titles,
)

title_result_window = Window(
    Format("{prefix}{title}\n\n<blockquote>{buffs}</blockquote>"),
    Button(
        Const("🎲 Открыть ещё раз"),
        id="open_title_again",
        on_click=on_open_title,
    ),
    SwitchTo(
        Const("⬅️ В магазин титулов"),
        id="back_to_titles",
        state=ShopSG.titles,
    ),
    getter=get_title_result_data,
    state=ShopSG.titles_result,
)

vip_window = Window(
    Format(shop.VIP),
    Column(
        Select(
            Format("{item[button_text]}"),
            id="vip_items",
            item_id_getter=operator.itemgetter("id"),
            items="items",
            type_factory=int,
            on_click=on_vip_purchase,
        )
    ),
    SwitchTo(Const("⬅️ Назад"), id="back_to_main", state=ShopSG.main),
    getter=get_vip_data,
    state=ShopSG.vip,
)

shop_dialog = Dialog(
    main_window,
    daily_window,
    vip_window,
    title_window,
    title_result_window,
)
