import asyncio

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from animecards.backend.bot.handlers import setup_routers
from animecards.backend.bot.utils.dispatcher import setup_dispatcher
from animecards.backend.bot.utils.logger import setup_logger
from animecards.config_reader import config
from animecards.database.session import create_engine, create_sessionmaker, init_db


async def _run() -> None:
    engine = create_engine(config)
    sessionmaker = create_sessionmaker(engine)
    await init_db(engine)

    bot = Bot(
        token=config.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = setup_dispatcher(sessionmaker)
    dispatcher["engine"] = engine
    dispatcher["sessionmaker"] = sessionmaker
    setup_routers(dispatcher)

    await dispatcher.start_polling(bot)


def main() -> None:
    setup_logger()
    asyncio.run(_run())
