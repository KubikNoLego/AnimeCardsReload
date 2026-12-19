from typing import Any

from aiogram_dialog import DialogManager
from dishka.integrations.aiogram_dialog import FromDishka, inject

from animecards.backend.bot.utils.format import format_title_buffs
from animecards.backend.bot.utils.plural import plural
from animecards.backend.bot.utils.shop_items import daily_shop_text
from animecards.backend.services import ShopService, UserService
from animecards.backend.services.gachaservice import GachaConfig
from animecards.backend.services.profileservice import ProfileService
from animecards.backend.services.titleservice import TitleService
from animecards.backend.services.vipservice import VipService
from animecards.backend.settings import Settings


@inject
async def get_daily_shop_data(
    dialog_manager: DialogManager,
    shop_service: FromDishka[ShopService],
    user_service: FromDishka[UserService],
    **kwargs: Any,
) -> dict[str, Any]:
    """Возвращает данные для окна ежедневного магазина."""

    user_id = dialog_manager.event.from_user.id

    user = await user_service.get_user(user_id)

    if not user:
        return {"balance": "0", "items_text": "Информация недоступна"}

    items = await shop_service.get_daily_items(user_id)

    return {
        "balance": f"{user.balance:,}".replace(",", " "),
        "items_text": daily_shop_text(items),
        "items": [
            {
                "id": item.id,
                "button_text": (
                    f"✅ {item.name} — уже куплено"
                    if purchased
                    else f"🛒 {item.name} — {item.price} ¥"
                ),
            }
            for item, purchased in items
        ],
        "shop_message": dialog_manager.dialog_data.get("shop_message", ""),
    }


@inject
async def get_vip_data(settings: FromDishka[Settings], **kwargs):

    return {
        "yen_bonus_percent": int(settings.vip.yen_bonus_percent * 100),
        "luck_bonus": int(settings.vip.luck_bonus * 100),
        "seasonal_banner_discount": int(settings.vip.seasonal_banner_discount * 100),
        "standard_banner_time_reduction": settings.vip.standard_banner_time_reduction,
        "items": [
            {
                "id": months,
                "button_text": (
                    f"{months} {plural(months, 'месяц', 'месяца', 'месяцев')} — ⭐ {cost}"
                ),
            }
            for (months, cost) in settings.vip.prices.items()
        ],
    }


@inject
async def get_title_data(
    profile_service: FromDishka[ProfileService],
    config: FromDishka[GachaConfig],
    dialog_manager: DialogManager,
    **kwargs,
):
    user_id = dialog_manager.event.from_user.id
    title = await profile_service.get_title(user_id)
    try:
        buffs = format_title_buffs(title.buffs)
    except:
        buffs = "Нет баффов"
    return {
        "title": title.name or "Отсутсвует...",
        "buffs": buffs,
        "cost": config.title_open_cost,
    }


async def get_title_result_data(
    dialog_manager: DialogManager,
    **kwargs,
) -> dict[str, Any]:
    data = dialog_manager.dialog_data

    return {
        "title": data["result_title"],
        "buffs": data["result_buffs"],
        "prefix": "🆕 " if data["is_new"] else "",
    }
