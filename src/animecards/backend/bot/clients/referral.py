import logging

import httpx

from animecards.backend.bot.models.referral import ReferralQR
from animecards.backend.services.abstract import HTTPService

logger = logging.getLogger(__name__)


class ReferralServiceClient(HTTPService):
    async def get_qr_picture(self, referral: ReferralQR) -> bytes:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/render/referral_qr",
                json={"context": referral.model_dump(mode="json")},
            )
            response.raise_for_status()
            logger.debug(
                "Ответ сервера рендеринга для пользователя: %s", referral.username
            )
            return response.content
