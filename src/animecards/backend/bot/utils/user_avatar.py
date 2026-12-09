from pathlib import Path

from aiogram import Bot

from animecards.database.models.paths import ASSETS_DIR


async def download_avatar(bot: Bot, user_id: int, tmpdir: Path) -> str:
    fallback = str(ASSETS_DIR / "no_photo.jpg")

    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
    # Любой сбой Telegram API не должен ломать карточку профиля.
    except Exception:  # noqa: BLE001
        return fallback

    if not photos.photos:
        return fallback

    try:
        file = await bot.get_file(photos.photos[0][-1].file_id)
        destination = tmpdir / f"{user_id}.jpg"
        await bot.download_file(file.file_path, destination)  # pyright: ignore[reportArgumentType]
        return str(destination)
    except Exception:  # noqa: BLE001
        return fallback
