from typing import Any

from aiogram.types import CallbackQuery, LabeledPrice
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from dishka.integrations.aiogram_dialog import FromDishka, inject

from animecards.backend.bot.utils.format import format_title_buffs
from animecards.backend.exceptions import AnimeCardsError
from animecards.backend.services import GachaService, ShopService
from animecards.backend.settings import Settings

from .states import ShopSG


@inject
async def on_daily_item_click(
    callback: CallbackQuery,
    widget: Any,
    manager: DialogManager,
    item_id: int,
    shop_service: FromDishka[ShopService],
) -> None:
    user_id = callback.from_user.id

    # Повторно получаем актуальный список товаров.
    items = await shop_service.get_daily_items(user_id)

    selected = next(
        ((item, purchased) for item, purchased in items if item.id == item_id),
        None,
    )

    if selected is None:
        manager.dialog_data["shop_message"] = "❌ Этот товар больше недоступен."
        return

    item, purchased = selected

    if purchased:
        manager.dialog_data["shop_message"] = "❌ Ты уже покупал этот товар сегодня."
        return

    try:
        result = await shop_service.add_item(
            item.code,
            user_id,
            price=item.price,
        )
    except AnimeCardsError as error:
        manager.dialog_data["shop_message"] = f"❌ {error.message}"
        return

    manager.dialog_data["shop_message"] = f"✅ {result}"


@inject
async def on_vip_purchase(
    callback: CallbackQuery,
    widget: Any,
    manager: DialogManager,
    item_id: int,
    settings: FromDishka[Settings],
) -> None:
    months = item_id

    if months not in settings.vip.prices:
        return

    price = settings.vip.prices[months]
    user_id = callback.from_user.id

    await callback.bot.send_invoice(
        chat_id=user_id,
        title=f"VIP на {months} мес.",
        description=f"Оформление VIP-подписки на {months} месяцев.",
        payload=f"vip:{user_id}:{months}",
        currency="XTR",
        prices=[
            LabeledPrice(
                label=f"VIP на {months} мес.",
                amount=price,
            ),
        ],
        provider_token="",
    )


@inject
async def on_open_title(
    callback: CallbackQuery,
    widget: Button,
    dialog_manager: DialogManager,
    gacha_service: FromDishka[GachaService],
):
    try:
        title, is_new = await gacha_service.open_title(callback.from_user.id)
    except AnimeCardsError as error:
        await callback.answer(error.message, show_alert=True)
        return

    dialog_manager.dialog_data.update(
        {
            "result_title": title.name,
            "result_buffs": format_title_buffs(title.buffs),
            "is_new": is_new,
        }
    )

    await dialog_manager.switch_to(ShopSG.titles_result)
    await callback.answer()
