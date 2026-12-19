from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.kbd import Back, Button, Cancel, Row, SwitchTo
from aiogram_dialog.widgets.media import DynamicMedia
from aiogram_dialog.widgets.text import Const, Format

from animecards.backend.bot.messages import banners

from .getter import (
    change_page,
    get_info_data,
    get_open_result_data,
    get_season_banner_data,
    get_standard_banner_data,
)
from .handlers import open_banner, open_season, open_standard
from .states import GachaSG

main_window = Window(
    Format(banners.BANNERS),
    Button(Const("Стандартный баннер"), on_click=open_standard, id="open_standard"),
    Button(Const("Сезонный баннер"), on_click=open_season, id="open_season"),
    SwitchTo(Const("ℹ️ Подробнее"), state=GachaSG.info, id="open_info"),
    state=GachaSG.main,
)

info_window = Window(
    Format("{page_text}"),
    Row(
        Button(
            Const("◀️"),
            id="info_prev",
            on_click=change_page,
            when="has_prev",
        ),
        Button(
            Const("▶️"),
            id="info_next",
            on_click=change_page,
            when="has_next",
        ),
    ),
    SwitchTo(Const("↩️ Назад"), state=GachaSG.main, id="open_main"),
    getter=get_info_data,
    state=GachaSG.info,
)

standard_window = Window(
    Format(banners.STANDARD_BANNER),
    Button(
        Const("Открыть ×1"),
        id="open_1",
        on_click=open_banner,
    ),
    SwitchTo(Const("↩️ Назад"), state=GachaSG.main, id="open_main"),
    getter=get_standard_banner_data,
    state=GachaSG.standard_banner,
)

season_window = Window(
    DynamicMedia("image", when="has_image"),
    Format(banners.SEASON_BANNER),
    Button(
        Const("Открыть ×1"),
        id="open_1",
        on_click=open_banner,
    ),
    Button(
        Const("Открыть ×10"),
        id="open_10",
        on_click=open_banner,
    ),
    SwitchTo(Const("↩️ Назад"), state=GachaSG.main, id="open_main"),
    getter=get_season_banner_data,
    state=GachaSG.season_banner,
)

result_window = Window(
    DynamicMedia("image", when="has_image"),
    Format("{result_text}"),
    Button(
        Const("🔄 Открыть ещё раз"),
        id="open_again",
        on_click=open_banner,
    ),
    SwitchTo(
        Const("↩️ К баннерам"),
        state=GachaSG.main,
        id="open_main",
    ),
    getter=get_open_result_data,
    state=GachaSG.open_result,
)

gacha_dialog = Dialog(
    main_window,
    info_window,
    standard_window,
    season_window,
    result_window,
)
