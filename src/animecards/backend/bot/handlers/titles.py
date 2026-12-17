from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka

from animecards.backend.bot.keyboards.titles import (
    spin_again_keyboard,
    title_shop_keyboard,
)
from animecards.backend.bot.messages.titles import MAIN
from animecards.backend.bot.middlewares.throttling import ThrottlingMiddleware
from animecards.backend.bot.utils.format import format_title_buffs
from animecards.backend.exceptions import AnimeCardsError
from animecards.backend.services.gachaservice import GACHA_CONFIG, GachaService
from animecards.backend.services.profileservice import ProfileService

router = Router()
router.callback_query.middleware(
    ThrottlingMiddleware(
        delay=1.5,
        callback_prefixes=("open_title",),
    )
)


@router.callback_query(F.data == "title_shop")
async def _(callback: CallbackQuery, profile_service: FromDishka[ProfileService]):
    title = await profile_service.get_title(callback.from_user.id)
    await callback.message.answer(
        MAIN.format(
            title=title.name,
            buffs=format_title_buffs(title.buffs),
            cost=GACHA_CONFIG.title_open_cost,
        ),
        reply_markup=title_shop_keyboard(),
    )
    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass
    finally:
        await callback.answer()


@router.callback_query(F.data == "open_title")
async def _(callback: CallbackQuery, gacha_service: FromDishka[GachaService]):
    try:
        title, is_new = await gacha_service.open_title(callback.from_user.id)
    except AnimeCardsError as error:
        await callback.answer(error.message, show_alert=True)
        return

    await callback.message.answer(
        f"<b>{'🆕 ' if is_new else ''}{title.name}</b>\n<blockquote>{format_title_buffs(title.buffs)}</blockquote>",
        reply_markup=spin_again_keyboard(),
    )
    await callback.message.delete()
    await callback.answer()
