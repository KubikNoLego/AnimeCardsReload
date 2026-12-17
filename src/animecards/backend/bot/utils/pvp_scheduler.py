"""Фоновая задача PvP: подбор соперников и завершение сезонов.

Цикл периодический и идемпотентный: уже обработанные матчи удаляются
из очереди, а завершение сезона защищено от повторного выполнения
(условный UPDATE ``seasons.finished_at``).
"""

import asyncio
import logging

from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.bot.services.pvp import PvPNotifier
from animecards.backend.bot.services.referral import ReferralNotifier
from animecards.backend.services.pvpservice import (
    PvPMatchmakingService,
    PvPSeasonService,
)
from animecards.backend.services.referralservice import ReferralReward

logger = logging.getLogger(__name__)


async def run_pvp_scheduler(
    bot: Bot,
    sessionmaker: async_sessionmaker[AsyncSession],
    *,
    interval: float = 5.0,
) -> None:
    """Периодически обрабатывает очередь PvP и завершившиеся сезоны."""
    logger.info("PvP-планировщик запущен: interval=%s", interval)
    matchmaking = PvPMatchmakingService(sessionmaker)
    season_service = PvPSeasonService(sessionmaker)
    notifier = PvPNotifier(bot)
    referral_notifier = ReferralNotifier(bot)

    while True:
        try:
            for finished in await matchmaking.process_queue():
                await notifier.send_match_result(finished)

            referral_rewards: list[ReferralReward] = []
            finished_seasons = await season_service.finish_expired_seasons(
                on_referral_reward=referral_rewards.append
            )
            for season_id in finished_seasons:
                logger.info("Сезон %s завершён, награды выданы", season_id)

            for reward in referral_rewards:
                await referral_notifier.send_reward(reward)
        except asyncio.CancelledError:
            logger.info("PvP-планировщик остановлен")
            raise
        except Exception:
            logger.exception("PvP-планировщик: ошибка цикла обработки")

        await asyncio.sleep(interval)
