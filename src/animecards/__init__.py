import asyncio
import contextlib
import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dishka import make_async_container
from dishka.integrations.aiogram import AiogramProvider, setup_dishka
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from animecards.backend.bot.handlers import setup_routers
from animecards.backend.bot.pagination import register_default_targets
from animecards.backend.bot.utils.dispatcher import setup_dispatcher
from animecards.backend.bot.utils.logger import setup_logger
from animecards.backend.bot.utils.pvp_scheduler import run_pvp_scheduler
from animecards.backend.config_reader import Config, config
from animecards.backend.providers import (
    ConfigProvider,
    DatabaseProvider,
    ServiceProvider,
)
from animecards.backend.services.inventoryservice import InventoryService
from animecards.database.session import init_db

logger = logging.getLogger(__name__)


async def _run() -> None:
    logger.info("Запуск приложения AnimeCards")
    container = make_async_container(
        ConfigProvider(),
        DatabaseProvider(),
        ServiceProvider(),
        AiogramProvider(),
    )

    bot: Bot | None = None
    dispatcher = None
    scheduler_task: asyncio.Task | None = None

    try:
        settings = await container.get(Config)
        engine = await container.get(AsyncEngine)
        sessionmaker = await container.get(async_sessionmaker[AsyncSession])

        await init_db(engine)

        bot = Bot(
            token=config.BOT_TOKEN.get_secret_value(),
            default=DefaultBotProperties(
                parse_mode=ParseMode.HTML,
            ),
        )

        dispatcher = setup_dispatcher(sessionmaker, settings)
        setup_routers(dispatcher)

        setup_dishka(
            container=container,
            router=dispatcher,
            auto_inject=True,
        )

        inventory_service = await container.get(InventoryService)
        register_default_targets(inventory_service)

        scheduler_task = asyncio.create_task(run_pvp_scheduler(bot, sessionmaker))

        await bot.delete_webhook(drop_pending_updates=True)

        logger.info("Бот инициализирован, запуск polling")
        await dispatcher.start_polling(bot)

    finally:
        logger.info("Остановка приложения AnimeCards")
        if scheduler_task is not None:
            scheduler_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await scheduler_task

        if dispatcher is not None:
            await dispatcher.storage.close()

        if bot is not None:
            await bot.session.close()

        # Закрываем engine и остальные ресурсы Dishka.
        await container.close()


def main() -> None:
    """Точка входа `uv run animecards` — только Telegram-бот."""
    setup_logger()
    asyncio.run(_run())
