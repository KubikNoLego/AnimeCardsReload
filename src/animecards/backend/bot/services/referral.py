import logging
from pathlib import Path

import httpx

from animecards.backend.bot.clients.referral import ReferralServiceClient
from animecards.backend.bot.models.referral import DEFAULT_AVATAR, ReferralQR


logger = logging.getLogger(__name__)


class ReferralImageService:
    def __init__(self, client: ReferralServiceClient | None = None) -> None:
        self.client = client or ReferralServiceClient()

    async def create_qr_image(
        self,
        user_id: int,
        username: str,
        referral_link: str,
        avatar: Path | str | None = None,
    ) -> bytes:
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