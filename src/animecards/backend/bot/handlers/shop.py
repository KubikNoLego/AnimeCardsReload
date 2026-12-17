from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka

from animecards.backend.bot.keyboards.data.shop import DailyShopBuy
from animecards.backend.bot.keyboards.shop import daily_shop_kb, shop_kb
from animecards.backend.bot.messages.shop import SHOP
from animecards.backend.bot.utils.shop_items import daily_shop_text
from animecards.backend.exceptions import AnimeCardsError
from animecards.backend.services.shopservice import ShopService

router = Router()


@router.message(F.text == "🛒 Магазин")
async def _(message: Message):
    await message.answer(SHOP, reply_markup=shop_kb())


@router.callback_query(F.data == "daily_shop")
async def _(callback: CallbackQuery, shop_service: FromDishka[ShopService]):
    items = await shop_service.get_daily_items(callback.from_user.id)
    await callback.message.answer(
        daily_shop_text(items), reply_markup=daily_shop_kb(items)
    )
    await callback.message.delete()
    await callback.answer()


@router.callback_query(DailyShopBuy.filter())
async def _(
    callback: CallbackQuery,
    shop_service: FromDishka[ShopService],
    callback_data: DailyShopBuy,
):

    item_id = callback_data.item_id

    daily_items = await shop_service.get_daily_items(callback.from_user.id)
    item = next(
        (item for item, _ in daily_items if item.id == item_id),
        None,
    )
    if item is None:
        await callback.answer("Этот предмет сейчас не продаётся", show_alert=True)
        return

    try:
        await shop_service.add_item(
            item.code,
            callback.from_user.id,
            price=item.price,
        )
    except AnimeCardsError as error:
        await callback.answer(error.message, show_alert=True)
        return

    items = await shop_service.get_daily_items(callback.from_user.id)
    await callback.message.edit_text(
        daily_shop_text(items),
        reply_markup=daily_shop_kb(items),
    )
    await callback.answer("Покупка успешна")


@router.callback_query(F.data == "shop_menu")
async def _(callback: CallbackQuery):
    await callback.message.answer(SHOP, reply_markup=shop_kb())
    await callback.answer()
