import asyncio
import contextlib

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from animecards.backend.bot.handlers import setup_routers
from animecards.backend.bot.utils.dispatcher import setup_dispatcher
from animecards.backend.bot.utils.logger import setup_logger
from animecards.backend.bot.utils.pvp_scheduler import run_pvp_scheduler
from animecards.backend.config_reader import config
from animecards.database.session import create_engine, create_sessionmaker, init_db


async def _run() -> None:
    engine = create_engine(config)
    sessionmaker = create_sessionmaker(engine)
    await init_db(engine)

    bot = Bot(
        token=config.BOT_TOKEN.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = setup_dispatcher(sessionmaker)
    dispatcher["engine"] = engine
    dispatcher["sessionmaker"] = sessionmaker
    setup_routers(dispatcher)

    scheduler_task = asyncio.create_task(run_pvp_scheduler(bot, sessionmaker))
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dispatcher.start_polling(bot)
    finally:
        scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await scheduler_task


def main() -> None:
    """Точка входа `uv run animecards` — только Telegram-бот."""
    setup_logger()
    asyncio.run(_run())
