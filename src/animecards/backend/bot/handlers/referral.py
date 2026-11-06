import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery

from animecards.backend.bot.services import ReferralImageService
from animecards.backend.bot.utils.user_avatar import download_avatar
from animecards.backend.bot.utils.settings import Settings
from animecards.backend.services import ReferralService

from ..messages import referral

logger = logging.getLogger(__name__)

router = Router()


@router.callback_query(F.data == "referrals")
async def _(
    callback: CallbackQuery,
    referral_service: ReferralService,
    referral_image_service: ReferralImageService,
):
    bot_username = (await callback.bot.get_me()).username

    user = callback.from_user
    with TemporaryDirectory(prefix="animecards_avatar_") as tmpdir:
        avatar = await download_avatar(callback.bot, user.id, Path(tmpdir))
        referral_link = referral_service.get_referral_link(bot_username, user.id)
        qr_image = await referral_image_service.create_qr_image(
            user_id=user.id,
            username=user.username or user.full_name,
            referral_link=referral_link,
            avatar=avatar
        )

    referral_count = await referral_service.get_count_of_referrals(user.id)
    rewards_sum, rewards_total = await referral_service.get_rewards_stat(user.id)
    caption = referral.REFERRAL.format(
        referral_link=referral_link,
        reward_amount=Settings.referral.reward_amount,
        rewards_sum=rewards_sum,
        rewards_total=rewards_total,
        referrals_count=referral_count,
    )
    logger.info("Пользователь запросил реферальную ссылку: user=%s", user.id)
    await callback.message.answer_photo(
        photo=BufferedInputFile(qr_image, filename="referral.png"),
        caption=caption,
    )
    await callback.message.delete()