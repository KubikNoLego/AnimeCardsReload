"""Создание и настройка диспетчера бота."""

import logging
from datetime import timedelta

from aiogram import Dispatcher
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types.error_event import ErrorEvent
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.bot.middlewares import (
    ThrottlingMiddleware,
    UpdateUserMiddleware,
)
from animecards.backend.config_reader import Config

logger = logging.getLogger(__name__)


async def log_unhandled_error(event: ErrorEvent) -> None:
    """Логирует необработанные исключения при обработке обновлений."""
    update_id = event.update.update_id if event.update is not None else "-"
    logger.error(
        "Необработанная ошибка при обработке обновления: update_id=%s",
        update_id,
        exc_info=event.exception,
    )


def setup_dispatcher(
    sessionmaker: async_sessionmaker[AsyncSession],
    settings: Config,
    *,
    throttling_delay: float = 2,
) -> Dispatcher:
    """Создаёт диспетчер, регистрирует события и мидлвари.

    :param sessionmaker: фабрика асинхронных сессий БД.
    :param throttling_delay: задержка антиспама в секундах.
    """
    redis_ttl = timedelta(days=3)
    dispatcher = Dispatcher(
        storage=RedisStorage.from_url(
            settings.REDIS_URL,
            key_builder=DefaultKeyBuilder(with_destiny=True),
            state_ttl=redis_ttl,
            data_ttl=redis_ttl,
        ),
    )

    dispatcher.update.outer_middleware(UpdateUserMiddleware(sessionmaker))
    dispatcher.message.outer_middleware(ThrottlingMiddleware(delay=throttling_delay))
    dispatcher.errors.register(log_unhandled_error)
    return dispatcher
