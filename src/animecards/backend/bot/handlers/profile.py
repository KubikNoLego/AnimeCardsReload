from pathlib import Path
from tempfile import TemporaryDirectory

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from animecards.backend.bot.filters.private import Private
from animecards.backend.bot.keyboards.profile import profile_kb
from animecards.backend.bot.services import ProfileImageService
from animecards.backend.bot.utils.user_avatar import download_avatar


router = Router()

async def _send_profile_message(message: Message, user_id: int,
                                profile_service: ProfileImageService):
     with TemporaryDirectory(prefix="animecards_avatar_") as tmpdir:
        avatar_path = await download_avatar(message.bot, user_id,
                                        Path(tmpdir))

        image, caption = await profile_service.get_profile_card(
            user_id,
            avatar=avatar_path,
        )
        if image:
            await message.answer_photo(
                photo=BufferedInputFile(image, filename="profile.png"),
                caption=caption,
                reply_markup=profile_kb()
            )
            return

        await message.answer(caption, disable_web_page_preview=True, reply_markup=profile_kb())

@router.message(F.text == "👤 Профиль", Private())
async def _(message: Message, profile_image_service: ProfileImageService):
    await _send_profile_message(message, message.from_user.id, profile_image_service)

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
    except LookupError:
        ...
