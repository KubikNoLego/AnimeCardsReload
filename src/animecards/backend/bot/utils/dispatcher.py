"""Создание и настройка диспетчера бота."""

import logging
from typing import Any

from aiogram import Dispatcher
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, AsyncSession

from animecards.backend.bot.middlewares import ThrottlingMiddleware, UpdateUserMiddleware
from animecards.backend.bot.services import ProfileImageService, ReferralImageService
from animecards.backend.services import CardService, ReferralService, UserService
from animecards.backend.services.profileservice import ProfileService


logger = logging.getLogger(__name__)


async def on_startup(
    dispatcher: Dispatcher,
    sessionmaker: async_sessionmaker[AsyncSession],
    **kwargs: Any,
) -> None:
    dispatcher["user_service"] = UserService(sessionmaker)
    dispatcher["profile_service"] = ProfileService(sessionmaker)
    dispatcher["profile_image_service"] = ProfileImageService(sessionmaker)
    dispatcher["card_service"] = CardService(sessionmaker)
    dispatcher["referral_service"] = ReferralService(sessionmaker)
    dispatcher["referral_image_service"] = ReferralImageService()
    dispatcher["sessionmaker"] = sessionmaker


    logger.info("Бот запущен, фабрика сессий БД инициализирована")


async def on_shutdown(
    engine: AsyncEngine,
    **kwargs: Any,
) -> None:
    logger.info("Закрытие пула соединений с БД...")
    await engine.dispose()
    logger.info("Бот остановлен")


def setup_dispatcher(
    sessionmaker: async_sessionmaker[AsyncSession],
    *,
    throttling_delay: float = 3.5,
) -> Dispatcher:
    """Создаёт диспетчер, регистрирует события и мидлвари.

    :param sessionmaker: фабрика асинхронных сессий БД.
    :param throttling_delay: задержка антиспама в секундах.
    """
    dispatcher = Dispatcher()
    dispatcher.startup.register(on_startup)
    dispatcher.shutdown.register(on_shutdown)

    dispatcher.update.outer_middleware(UpdateUserMiddleware(sessionmaker))
    dispatcher.message.outer_middleware(
        ThrottlingMiddleware(delay=throttling_delay))
    return dispatcher
