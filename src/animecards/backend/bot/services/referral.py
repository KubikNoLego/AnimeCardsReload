import asyncio
import logging
from pathlib import Path

import httpx
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError

from animecards.backend.bot.clients.referral import ReferralServiceClient
from animecards.backend.bot.messages import referral
from animecards.backend.bot.models.referral import DEFAULT_AVATAR, ReferralQR
from animecards.backend.services.referralservice import ReferralReward

logger = logging.getLogger(__name__)

_NOTIFY_ATTEMPTS = 3
_NOTIFY_DELAYS = (1.0, 2.0)


class ReferralImageService:
    def __init__(self) -> None:
        self.client = ReferralServiceClient()

    async def create_qr_image(
        self,
        user_id: int,
        username: str,
        referral_link: str,
        avatar: Path | str | None = None,
    ) -> bytes | None:
        request = ReferralQR(
            id=str(user_id),
            username=username,
            link=referral_link,
            avatar=avatar or DEFAULT_AVATAR,
        )
        try:
            return await self.client.get_qr_picture(request)
        except httpx.ConnectError:
            logger.error(
                "Не удалось создать QR-изображение: user_id=%s username=%s",
                user_id,
                username,
            )
            return None


class ReferralNotifier:
    """Отправляет пригласившим уведомления о начисленных наградах."""

    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def send_reward(self, reward: ReferralReward) -> None:
        """Уведомляет пригласившего о начислении реферальной награды.

        При временной недоступности Telegram повторяет попытки. Ошибка
        доставки не отменяет уже начисленную награду и не выбрасывается
        наружу.
        """
        text = referral.REWARD_GRANTED.format(
            cards_required=reward.cards_required,
            amount=reward.amount,
        )

        for attempt in range(1, _NOTIFY_ATTEMPTS + 1):
            try:
                await self._bot.send_message(
                    reward.referrer_id,
                    text,
                    parse_mode="HTML",
                )
            except TelegramForbiddenError:
                logger.warning(
                    "Реферальное уведомление не доставлено: "
                    "пользователь заблокировал бота: referrer=%s",
                    reward.referrer_id,
                )
                return
            except TelegramAPIError as exc:
                logger.warning(
                    "Ошибка отправки реферального уведомления: "
                    "referrer=%s attempt=%s/%s error=%s",
                    reward.referrer_id,
                    attempt,
                    _NOTIFY_ATTEMPTS,
                    exc,
                )
            except Exception:
                logger.exception(
                    "Неожиданная ошибка отправки реферального уведомления: referrer=%s",
                    reward.referrer_id,
                )
                return
            else:
                logger.info(
                    "Реферальное уведомление отправлено: referrer=%s amount=%s",
                    reward.referrer_id,
                    reward.amount,
                )
                return

            if attempt < _NOTIFY_ATTEMPTS:
                await asyncio.sleep(_NOTIFY_DELAYS[attempt - 1])

        logger.error(
            "Реферальное уведомление не доставлено после %s попыток: "
            "referrer=%s amount=%s",
            _NOTIFY_ATTEMPTS,
            reward.referrer_id,
            reward.amount,
        )
