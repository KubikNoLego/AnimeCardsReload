from pathlib import Path
from tempfile import TemporaryDirectory

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message

from animecards.backend.bot.filters.private import Private
from animecards.services import ProfileService
from animecards.backend.bot.utils.user_avatar import download_avatar
from animecards.database.models.paths import ASSETS_DIR


router = Router()

async def _send_profile_message(message: Message, user_id: int,
                                profile_service: ProfileService):
     with TemporaryDirectory(prefix="animecards_avatar_") as tmpdir:
        avatar_path = await download_avatar(message.bot, user_id,
                                        Path(tmpdir))

        image, caption = await profile_service.get_profile_card(
            user_id,
            avatar=avatar_path,
        )

        await message.answer_photo(
            photo=BufferedInputFile(image, filename="profile.png"),
            caption=caption,
        )

@router.message(F.text == "👤 Профиль", Private())
async def _(message: Message, profile_service: ProfileService):
    await _send_profile_message(message, message.from_user.id, profile_service)

@router.message(Command("profile"))
async def _(message: Message, profile_service: ProfileService):
    await _send_profile_message(message, message.from_user.id, profile_service)


@router.message(Command("профиль", "стата", "стат", "stat", prefix="."))
async def _(message: Message, profile_service: ProfileService):
    tg_user = message.from_user
    if message.reply_to_message:
        tg_user = message.reply_to_message.from_user

    try:
        await _send_profile_message(message, tg_user.id, profile_service)
    except LookupError:
        ...
