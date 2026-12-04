import logging
from html import escape

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message, FSInputFile
from httpx import HTTPError

from animecards.backend.bot.middlewares.throttling import ThrottlingMiddleware
from animecards.backend.bot.services import BannerImageService
from animecards.backend.bot.keyboards.banners import banners_kb, open_banner, reopen_banner
from animecards.backend.bot.keyboards.data.banner import BannerData, BannerOpenData
from animecards.backend.bot.settings import Settings as settings
from animecards.backend.bot.utils.format import format_cards_to_lines
from animecards.backend.bot.utils.time_format import next_open
from animecards.backend.services import SeasonService
from animecards.backend.bot.messages.banners import BANNERS, OPEN_RESULT, STANDARD_BANNER, SEASON_BANNER
from animecards.backend.services.bannerservice import BannerService
from animecards.backend.services.gachaservice import GachaService
from animecards.backend.services.userservice import UserService
from animecards.backend.services.verseservice import VerseService
from animecards.database.models.banners import BannerPity
from animecards.backend.expections import EconomyError


logger = logging.getLogger(__name__)

router = Router()
router.callback_query.middleware(
    ThrottlingMiddleware(
        delay=2.5,
        callback_prefixes=(BannerOpenData.__prefix__,),
    )
)

def format_pity(pity: BannerPity):
    pities_text = ''
    pities_text += f"<b>S {pity.s} / {settings.gacha.pity_s}</b>"
    pities_text += f"\n<b>SR {pity.sr} / {settings.gacha.pity_sr}</b>"
    pities_text += f"\n<b>SSR {pity.ssr} / {settings.gacha.pity_ssr}</b>"
    return pities_text

@router.message(F.text == "🎴 Баннеры")
async def _(message: Message, season_service: SeasonService):
    banners = await season_service.get_active_banners()

    if not banners:
        await message.answer("Сейчас активных сезонных баннеров нет.")
        return

    await message.answer(
        BANNERS.format(
            shiny_chance = settings.gacha.shiny_chance*100, 
            open_cost = settings.gacha.open_cost
        ),
        reply_markup=banners_kb(banners)
    )

@router.callback_query(BannerData.filter())
async def _(
    callback: CallbackQuery, 
    callback_data: BannerData,
    banner_service: BannerService,
    user_service: UserService,
    verse_service: VerseService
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
                daily_verse = daily_verse.pretty_name,
                pities = formated_pity
            ),
            reply_markup=open_banner(banner_id, 1)
        )
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.answer()
        return

    text = SEASON_BANNER.format(
                banner_name = banner.name,
                cards = "\n".join(
                    [
                        f"<b>{bannercard.card.name}</b> ( <i>{bannercard.card.rarity.name}</i> )" 
                        for bannercard in banner.cards
                    ]
                ),
                pities = formated_pity,
                free_spins = 0,
                cost = (settings.gacha.open_cost if not user.vip else f"<s>{settings.gacha.open_cost}</s> {int(settings.gacha.open_cost * (1-settings.vip.seasonal_banner_discount))}")
            )

    keyboard = open_banner(banner_id, 1, 10)
    
    if banner.image:
        await callback.message.answer_photo(
            photo = FSInputFile(banner.image_path),
            caption = text,
            reply_markup=keyboard
        )

    else:
    
        await callback.message.answer(
            text,
            reply_markup=keyboard
        )

    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass
    await callback.answer()

@router.callback_query(BannerOpenData.filter())
async def _(
    callback: CallbackQuery,
    callback_data: BannerOpenData,
    gacha_service: GachaService,
    season_service: SeasonService,
    banner_service: BannerService,
    banner_image_service: BannerImageService,
):
    banner_id, amount = callback_data.id, callback_data.amount

    active_banners = await season_service.get_active_banners()
    is_active_banner = any([banner_id == banner.id for banner in active_banners])
    if not is_active_banner:
        await callback.answer("Баннер недоступен...")
        return

    if not await gacha_service.check_req(
        banner_id,
        callback.from_user.id,
        amount,
    ):
        if banner_id == settings.gacha.standard_banner_id:
            answer = "Стандартный баннер пока недоступен"
        else:
            answer = str(EconomyError("Недостаточно йен"))
        await callback.answer(answer, show_alert=True)
        return

    try:
        yens, bonus_from_yen_boost, bonus, cards = await gacha_service.open_banner(
            banner_id, callback.from_user.id, amount
        )
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
        return

    banner = next(banner for banner in active_banners if banner.id == banner_id)
    pity = await banner_service.find_pity(callback.from_user.id, banner_id)
    if pity is None:
        raise LookupError(
            f"Счётчик гаранта не найден после открытия баннера id={banner_id}"
        )

    await callback.answer("Создаём изображение с результатами...")

    text = OPEN_RESULT.format(
            cards = format_cards_to_lines(cards), 
            pities = (
                f"SSR - {pity.ssr} / {settings.gacha.pity_ssr}\n" +
                f"SR - {pity.sr} / {settings.gacha.pity_sr}\n" +
                f"S - {pity.s} / {settings.gacha.pity_s}\n"
            ), 
            yens = yens+bonus_from_yen_boost, 
            bonus = bonus
        )

    try:
        picture = await banner_image_service.get_cards_picture(
            user_id=callback.from_user.id,
            banner_name=banner.name,
            cards=cards,
            pity=pity
        )
    except HTTPError:
        logger.error(
            "Не удалось создать изображение открытых карт: user=%s banner=%s",
            callback.from_user.id,
            banner_id
        )
        card_names = "\n".join(
            f"{'✨ ' if shiny else ''}<b>{escape(card.name)}</b> ({card.rarity.name})"
            for card, shiny in cards
        )
        await callback.message.answer(
            "Не удалось создать изображение открытых карт 😿\n\n"+text,
            reply_markup=reopen_banner(banner.id, amount)
        )
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        return

    await callback.message.answer_photo(
        photo=BufferedInputFile(picture, filename="opened_cards.png"),
        caption=text,
        reply_markup=reopen_banner(banner.id, amount)
    )

    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass
