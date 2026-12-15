"""Создание и настройка диспетчера бота."""

import logging
from datetime import timedelta
from typing import Any

from aiogram import Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from animecards.backend.bot.middlewares import (
    ThrottlingMiddleware,
    UpdateUserMiddleware,
)
from animecards.backend.bot.pagination import register_default_targets
from animecards.backend.bot.services import (
    BannerImageService,
    ProfileImageService,
    ReferralImageService,
)
from animecards.backend.config_reader import config
from animecards.backend.services import (
    BannerService,
    CardService,
    InventoryService,
    ItemService,
    ReferralService,
    SeasonService,
    ShopService,
    UserService,
)
from animecards.backend.services.buffsservice import BuffsService
from animecards.backend.services.gachaservice import GachaService
from animecards.backend.services.profileservice import ProfileService
from animecards.backend.services.pvpservice import (
    PvPDeckService,
    PvPMatchmakingService,
    PvPSeasonService,
)
from animecards.backend.services.rarityservice import RarityService
from animecards.backend.services.titleservice import TitleService
from animecards.backend.services.verseservice import VerseService
from animecards.backend.services.vipservice import VipService

logger = logging.getLogger(__name__)


async def on_startup(
    dispatcher: Dispatcher,
    sessionmaker: async_sessionmaker[AsyncSession],
    **kwargs: Any,
) -> None:
    dispatcher["user_service"] = UserService(sessionmaker)
    dispatcher["profile_service"] = ProfileService(sessionmaker)
    dispatcher["title_service"] = TitleService(sessionmaker)
    dispatcher["profile_image_service"] = ProfileImageService(sessionmaker)
    dispatcher["vip_service"] = VipService(sessionmaker)
    dispatcher["card_service"] = CardService(sessionmaker)
    dispatcher["season_service"] = SeasonService(sessionmaker)
    dispatcher["rarity_service"] = RarityService(sessionmaker)
    dispatcher["referral_service"] = ReferralService(sessionmaker)
    dispatcher["referral_image_service"] = ReferralImageService()
    dispatcher["banner_image_service"] = BannerImageService()
    dispatcher["banner_service"] = BannerService(sessionmaker)
    dispatcher["buff_service"] = BuffsService(sessionmaker)
    dispatcher["verse_service"] = VerseService(sessionmaker)
    dispatcher["gacha_service"] = GachaService(sessionmaker)
    dispatcher["item_service"] = ItemService(sessionmaker)
    inventory_service = InventoryService(sessionmaker)
    dispatcher["inventory_service"] = inventory_service
    dispatcher["shop_service"] = ShopService(sessionmaker)
    dispatcher["pvp_deck_service"] = PvPDeckService(sessionmaker)
    dispatcher["pvp_matchmaking_service"] = PvPMatchmakingService(sessionmaker)
    dispatcher["pvp_season_service"] = PvPSeasonService(sessionmaker)
    dispatcher["sessionmaker"] = sessionmaker

    register_default_targets(inventory_service)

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
    throttling_delay: float = 2,
) -> Dispatcher:
    """Создаёт диспетчер, регистрирует события и мидлвари.

    :param sessionmaker: фабрика асинхронных сессий БД.
    :param throttling_delay: задержка антиспама в секундах.
    """
    redis_ttl = timedelta(days=3)
    dispatcher = Dispatcher(
        storage=RedisStorage.from_url(
            config.REDIS_URL,
            state_ttl=redis_ttl,
            data_ttl=redis_ttl,
        ),
    )
    dispatcher.startup.register(on_startup)
    dispatcher.shutdown.register(on_shutdown)

    dispatcher.update.outer_middleware(UpdateUserMiddleware(sessionmaker))
    dispatcher.message.outer_middleware(ThrottlingMiddleware(delay=throttling_delay))
    return dispatcher
