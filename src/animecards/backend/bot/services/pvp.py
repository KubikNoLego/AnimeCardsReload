"""Отправка PvP-уведомлений игрокам (результаты матчей)."""

import logging

from aiogram import Bot

from animecards.backend.bot.messages import pvp
from animecards.backend.services.pvpservice import FinishedMatch

logger = logging.getLogger(__name__)


class PvPNotifier:
    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def send_match_result(self, finished: FinishedMatch) -> None:
        """Отправляет результат матча обоим игрокам с их точки зрения."""
        for user_id in (finished.player1_id, finished.player2_id):
            try:
                await self._bot.send_message(
                    user_id,
                    pvp.format_match_result(finished, user_id),
                    parse_mode="HTML",
                )
            except Exception:
                logger.exception(
                    "Не удалось отправить результат матча %s игроку %s",
                    finished.match_id,
                    user_id,
                )
