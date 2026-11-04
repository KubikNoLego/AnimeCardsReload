"""Управление асинхронным движком и фабрикой сессий SQLAlchemy."""

import logging
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from animecards.backend.config_reader import Config
from .models import Base


logger = logging.getLogger(__name__)


def create_engine(
    settings: Config,
    *,
    echo: bool = False,
    **engine_kwargs: Any,
) -> AsyncEngine:
    """Создаёт асинхронный движок SQLAlchemy для PostgreSQL/SQLite."""
    db_url = settings.DB_URL.get_secret_value()

    default_kwargs: dict[str, Any] = {}
    if not db_url.startswith("sqlite"):
        default_kwargs = {
            "pool_size": 20,
            "max_overflow": 30,
            "pool_timeout": 60.0,
            "pool_recycle": 3600,
            "pool_pre_ping": True,
            "connect_args": {
                "timeout": 30
            },
        }
    default_kwargs.update(engine_kwargs)

    return create_async_engine(
        db_url,
        echo=echo,
        **default_kwargs,
    )


def create_sessionmaker(
    engine: AsyncEngine,
    *,
    expire_on_commit: bool = False,
) -> async_sessionmaker[AsyncSession]:
    """Создаёт фабрику асинхронных сессий `AsyncSession`."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=expire_on_commit,
    )


async def init_db(engine: AsyncEngine) -> None:
    """Создаёт таблицы БД по метаданным моделей (если их ещё нет)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Таблицы БД проверены/созданы")
