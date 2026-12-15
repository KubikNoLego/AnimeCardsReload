import logging
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from animecards.backend.bot.filters.private import Private
from animecards.backend.bot.keyboards.profile import profile_kb
from animecards.backend.bot.messages import referral
from animecards.backend.bot.messages.profile import BUFFS
from animecards.backend.bot.services import ProfileImageService
from animecards.backend.bot.services.referral import ReferralImageService
from animecards.backend.bot.utils.user_avatar import download_avatar
from animecards.backend.exceptions import UserNotFound
from animecards.backend.services.buffsservice import BuffsService
from animecards.backend.services.referralservice import ReferralService
from animecards.backend.settings import Settings

logger = logging.getLogger(__name__)


router = Router()


async def _send_profile_message(
    message: Message,
    user_id: int,
    profile_service: ProfileImageService,
    with_keyboard: bool = False,
):
    with TemporaryDirectory(prefix="animecards_avatar_") as tmpdir:
        avatar_path = await download_avatar(message.bot, user_id, Path(tmpdir))  # pyright: ignore[reportArgumentType]

        image, caption = await profile_service.get_profile_card(
            user_id,
            avatar=avatar_path,
        )
        reply_markup = profile_kb() if with_keyboard else None
        if image:
            await message.answer_photo(
                photo=BufferedInputFile(image, filename="profile.png"),
                caption=caption,
                reply_markup=reply_markup,
            )
            return

        await message.answer(
            caption, disable_web_page_preview=True, reply_markup=reply_markup
        )


@router.message(F.text == "👤 Профиль", Private())
async def _(message: Message, profile_image_service: ProfileImageService):
    await _send_profile_message(
        message, message.from_user.id, profile_image_service, with_keyboard=True
    )


@router.message(Command("profile"))
async def _(message: Message, profile_image_service: ProfileImageService):
    await _send_profile_message(message, message.from_user.id, profile_image_service)


@router.message(Command("профиль", "стата", "стат", "stat", prefix="."))
async def _(message: Message, profile_image_service: ProfileImageService):
    tg_user = message.from_user
    if message.reply_to_message:
        tg_user = message.reply_to_message.from_user

    try:
        await _send_profile_message(message, tg_user.id, profile_image_service)
    except LookupError, UserNotFound:
        ...


@router.callback_query(F.data == "buffs")
async def _(callback: CallbackQuery, buff_service: BuffsService):
    buffs = await buff_service.get_buffs(callback.from_user.id)
    await callback.message.answer(BUFFS.format(buffs=buffs))
    await callback.answer()


@router.message(Command("buffs"))
async def _(message: Message, buff_service: BuffsService):
    buffs = await buff_service.get_buffs(message.from_user.id)
    await message.answer(BUFFS.format(buffs=buffs))


@router.callback_query(F.data == "referrals")
async def _(
    callback: CallbackQuery,
    referral_service: ReferralService,
    referral_image_service: ReferralImageService,
):
    bot_username = (await callback.bot.get_me()).username

    user = callback.from_user
    with TemporaryDirectory(prefix="animecards_avatar_") as tmpdir:
        avatar = await download_avatar(callback.bot, user.id, Path(tmpdir))  # pyright: ignore[reportArgumentType]
        referral_link = referral_service.get_referral_link(bot_username, user.id)  # pyright: ignore[reportArgumentType]
        try:
            qr_image = await referral_image_service.create_qr_image(
                user_id=user.id,
                username=user.username or user.full_name,
                referral_link=referral_link,
                avatar=avatar,
            )
        except httpx.HTTPError:
            logger.error(
                "Не удалось создать QR-изображение: user_id=%s username=%s",
                user.id,
                user.username or user.full_name,
            )
            qr_image = None

    referral_count = await referral_service.get_count_of_referrals(user.id)
    rewards_sum, rewards_total = await referral_service.get_rewards_stat(user.id)
    caption = referral.REFERRAL.format(
        referral_link=referral_link,
        reward_amount=Settings.referral.reward_amount,
        rewards_sum=rewards_sum,
        rewards_total=rewards_total,
        referrals_count=referral_count,
    )
    if qr_image:
        await callback.message.answer_photo(
            photo=BufferedInputFile(qr_image, filename="referral.png"),
            caption=caption,
        )
    else:
        await callback.message.answer(caption)
    await callback.message.delete()
    await callback.answer()
