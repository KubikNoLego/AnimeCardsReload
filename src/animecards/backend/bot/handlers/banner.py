import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message
from dishka.integrations.aiogram import FromDishka
from httpx import HTTPError

from animecards.backend.bot.keyboards.banners import (
    banners_kb,
    open_banner,
    reopen_banner,
)
from animecards.backend.bot.keyboards.data.banner import BannerData, BannerOpenData
from animecards.backend.bot.messages.banners import (
    BANNERS,
    OPEN_RESULT,
    SEASON_BANNER,
    STANDARD_BANNER,
)
from animecards.backend.bot.middlewares.throttling import ThrottlingMiddleware
from animecards.backend.bot.services import BannerImageService, ReferralNotifier
from animecards.backend.bot.utils.format import format_cards_to_lines
from animecards.backend.bot.utils.time_format import next_open
from animecards.backend.exceptions import AnimeCardsError
from animecards.backend.services import SeasonService
from animecards.backend.services.bannerservice import BannerService
from animecards.backend.services.gachaservice import GACHA_CONFIG, GachaService
from animecards.backend.services.userservice import UserService
from animecards.backend.services.verseservice import VerseService
from animecards.backend.settings import Settings
from animecards.database.models.banners import BannerPity

logger = logging.getLogger(__name__)

router = Router()
router.callback_query.middleware(
    ThrottlingMiddleware(
        delay=2.5,
        callback_prefixes=(BannerOpenData.__prefix__,),
    )
)


def format_pity(pity: BannerPity):
    pities_text = ""
    pities_text += f"<b>S {pity.s} / {GACHA_CONFIG.pity_s}</b>"
    pities_text += f"\n<b>SR {pity.sr} / {GACHA_CONFIG.pity_sr}</b>"
    pities_text += f"\n<b>SSR {pity.ssr} / {GACHA_CONFIG.pity_ssr}</b>"
    return pities_text


@router.message(F.text == "🎴 Баннеры")
async def _(message: Message, season_service: FromDishka[SeasonService]):
    banners = await season_service.get_active_banners()

    if not banners:
        await message.answer("Сейчас активных сезонных баннеров нет.")
        return

    await message.answer(
        BANNERS.format(
            shiny_chance=GACHA_CONFIG.shiny_chance * 100,
            open_cost=GACHA_CONFIG.open_cost,
        ),
        reply_markup=banners_kb(banners),
    )


@router.callback_query(BannerData.filter())
async def _(
    callback: CallbackQuery,
    callback_data: BannerData,
    banner_service: FromDishka[BannerService],
    user_service: FromDishka[UserService],
    verse_service: FromDishka[VerseService],
):
    banner_id = callback_data.id
    banner = await banner_service.find_by_id(banner_id)
    if not banner:
        await callback.answer("Баннер недоступен...")
        return

    user = await user_service.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Пользователь не зарегистрирован")
        return

    pity = await banner_service.get_or_create_pity(user.id, banner_id)
    formated_pity = format_pity(pity)

    is_standard_banner = banner_service.STANDARD_BANNER_ID == banner_id
    if is_standard_banner:
        daily_verse = await verse_service.get_daily_verse()
        await callback.message.answer(
            STANDARD_BANNER.format(
                time=next_open(user.next_open_at),
                daily_verse=daily_verse.pretty_name,
                pities=formated_pity,
            ),
            reply_markup=open_banner(banner_id, 1),
        )
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.answer()
        return

    text = SEASON_BANNER.format(
        banner_name=banner.name,
        cards="\n".join(
            [
                f"<b>{bannercard.card.name}</b> ( <i>{bannercard.card.rarity.name}</i> )"
                for bannercard in banner.cards
            ]
        ),
        pities=formated_pity,
        free_spins=0,
        cost=(
            GACHA_CONFIG.open_cost
            if not user.vip
            else f"<s>{GACHA_CONFIG.open_cost}</s> {int(GACHA_CONFIG.open_cost * (1 - Settings.vip.seasonal_banner_discount))}"
        ),
    )

    keyboard = open_banner(banner_id, 1, 10)

    if banner.image_path:
        await callback.message.answer_photo(
            photo=FSInputFile(banner.image_path), caption=text, reply_markup=keyboard
        )

    else:
        await callback.message.answer(text, reply_markup=keyboard)

    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass
    await callback.answer()


@router.callback_query(BannerOpenData.filter())
async def _(
    callback: CallbackQuery,
    callback_data: BannerOpenData,
    gacha_service: FromDishka[GachaService],
    season_service: FromDishka[SeasonService],
    banner_service: FromDishka[BannerService],
    banner_image_service: FromDishka[BannerImageService],
):
    banner_id, amount = callback_data.id, callback_data.amount

    active_banners = await season_service.get_active_banners()
    is_active_banner = any(banner_id == banner.id for banner in active_banners)
    if not is_active_banner:
        await callback.answer("Баннер недоступен...")
        return

    if not await gacha_service.check_req(
        banner_id,
        callback.from_user.id,
        amount,
    ):
        if banner_id == GACHA_CONFIG.standard_banner_id:
            answer = "Стандартный баннер пока недоступен"
        else:
            answer = "Недостаточно йен"
        await callback.answer(answer, show_alert=True)
        return

    try:
        gacha_result = await gacha_service.open_banner(
            banner_id, callback.from_user.id, amount
        )
    except AnimeCardsError as error:
        await callback.answer(error.message, show_alert=True)
        return

    # Транзакция открытия уже завершена — уведомляем пригласившего,
    # если приглашённый им пользователь собрал необходимые карты.
    if gacha_result.referral_reward is not None and callback.bot is not None:
        await ReferralNotifier(callback.bot).send_reward(gacha_result.referral_reward)

    banner = next(banner for banner in active_banners if banner.id == banner_id)
    pity = await banner_service.find_pity(callback.from_user.id, banner_id)
    if pity is None:
        raise LookupError(
            f"Счётчик гаранта не найден после открытия баннера id={banner_id}"
        )

    await callback.answer("Создаём изображение с результатами...")

    text = OPEN_RESULT.format(
        cards=format_cards_to_lines(gacha_result.cards),
        pities=(
            f"SSR - {pity.ssr} / {GACHA_CONFIG.pity_ssr}\n"
            + f"SR - {pity.sr} / {GACHA_CONFIG.pity_sr}\n"
            + f"S - {pity.s} / {GACHA_CONFIG.pity_s}\n"
        ),
        yens=gacha_result.base_yens,
        bonus=gacha_result.buff_yens,
    )

    try:
        picture = await banner_image_service.get_cards_picture(
            user_id=callback.from_user.id,
            banner_name=banner.name,
            cards=gacha_result.cards,
            pity=pity,
        )
    except HTTPError:
        logger.error(
            "Не удалось создать изображение открытых карт: user=%s banner=%s",
            callback.from_user.id,
            banner_id,
        )
        await callback.message.answer(
            "Не удалось создать изображение открытых карт 😿\n\n" + text,
            reply_markup=reopen_banner(banner.id, amount),
        )
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        return

    await callback.message.answer_photo(
        photo=BufferedInputFile(picture, filename="opened_cards.png"),
        caption=text,
        reply_markup=reopen_banner(banner.id, amount),
    )

    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass
