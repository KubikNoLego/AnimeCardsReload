from datetime import date
from pathlib import Path

from aiogram.enums import ContentType
from aiogram.types import CallbackQuery
from aiogram_dialog.api.entities import MediaAttachment
from aiogram_dialog.api.protocols.manager import DialogManager
from aiogram_dialog.widgets.kbd import Button
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject

from animecards.backend.bot.messages.banners import (
    PITIES_INFO,
    SEASONAL_INFO,
    STANDARD_INFO,
)
from animecards.backend.bot.utils.format import format_pity
from animecards.backend.bot.utils.time_format import next_open
from animecards.backend.services import (
    BannerService,
    SeasonService,
    UserService,
    VerseService,
)
from animecards.backend.services.buffsservice import BuffsService
from animecards.backend.services.gachaservice import GachaConfig
from animecards.backend.settings import Settings

INFO_PAGES = [
    STANDARD_INFO,
    SEASONAL_INFO,
    PITIES_INFO,
]


@inject
async def get_info_data(
    dialog_manager: DialogManager,
    config: FromDishka[GachaConfig],
    settings: FromDishka[Settings],
    user_service: FromDishka[UserService],
    buff_service: FromDishka[BuffsService],
    **kwargs,
):
    page = dialog_manager.dialog_data.get("info_page", 0)

    user = await user_service.get_user(dialog_manager.event.from_user.id)
    buffs = await buff_service.get_buffs(user.id)

    return {
        "page_text": INFO_PAGES[page].format_map(
            {
                "shiny_chance": (config.shiny_chance + buffs.shiny) * 100,
                "open_cost": (
                    config.open_cost
                    if not user.vip
                    else f"<s>{config.open_cost}</s> {int(config.open_cost * (0 - settings.vip.seasonal_banner_discount))}"
                ),
            }
        ),
        "page_number": page + 1,
        "has_prev": page > 0,
        "has_next": page < len(INFO_PAGES) - 1,
    }


async def change_page(
    callback: CallbackQuery,
    button: Button,
    dialog_manager: DialogManager,
):
    page = dialog_manager.dialog_data.get("info_page", 0)

    if button.widget_id == "info_prev":
        page -= 1
    else:
        page += 1

    dialog_manager.dialog_data["info_page"] = page
    await dialog_manager.show()


async def get_open_result_data(
    dialog_manager: DialogManager,
    **kwargs,
):
    data = dialog_manager.dialog_data

    image_path = data.get("result_image_path")
    image = None

    if image_path and Path(image_path).is_file():
        image = MediaAttachment(
            type=ContentType.PHOTO,
            path=image_path,
        )

    return {
        "result_text": data.get("result_text", "Результат отсутствует"),
        "image": image,
        "has_image": image is not None,
    }


@inject
async def get_standard_banner_data(
    dialog_manager: DialogManager,
    user_service: FromDishka[UserService],
    verse_service: FromDishka[VerseService],
    banner_service: FromDishka[BannerService],
    config: FromDishka[GachaConfig],
    **kwargs,
):
    daily_verse = await verse_service.get_daily_verse()
    user = await user_service.get_user(dialog_manager.event.from_user.id)
    if not user:
        await dialog_manager.event.callback.answer("Пользователь не зарегистрирован")
        return
    pity = await banner_service.get_or_create_pity(
        user.id, BannerService.STANDARD_BANNER_ID
    )
    formated_pity = format_pity(pity, config)

    return {
        "time": next_open(user.next_open_at),
        "daily_verse": daily_verse.pretty_name,
        "pities": formated_pity,
    }


@inject
async def get_season_banner_data(
    dialog_manager: DialogManager,
    season_service: FromDishka[SeasonService],
    user_service: FromDishka[UserService],
    banner_service: FromDishka[BannerService],
    config: FromDishka[GachaConfig],
    settings: FromDishka[Settings],
    **kwargs,
):

    banners = await season_service.get_active_banners(date.today())
    if len(banners) != 2:
        await dialog_manager.event.callback.answer("Баннер недоступен...")
        return
    banner = banners[1]

    image = None
    if banner.image_path:
        image = MediaAttachment(type=ContentType.PHOTO, path=banner.image_path)

    user = await user_service.get_user(dialog_manager.event.from_user.id)
    if not user:
        await dialog_manager.event.callback.answer("Пользователь не зарегистрирован")
        return

    pity = await banner_service.get_or_create_pity(user.id, banner.id)
    formated_pity = format_pity(pity, config)

    return {
        "banner_name": banner.name,
        "image": image,
        "has_image": image is not None,
        "cards": "\n".join(
            [
                f"<b>{bannercard.card.name}</b> ( <i>{bannercard.card.rarity.name}</i> )"
                for bannercard in banner.cards
            ]
        ),
        "pities": formated_pity,
        "free_spins": 0,
        "cost": (
            config.open_cost
            if not user.vip
            else f"<s>{config.open_cost}</s> {int(config.open_cost * (1 - settings.vip.seasonal_banner_discount))}"
        ),
        "balance": user.balance,
    }
