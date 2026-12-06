import logging

import httpx

from animecards.backend.bot.models.profile import ProfileClientRequest
from animecards.backend.services.abstract import HTTPService

logger = logging.getLogger(__name__)


class ProfileServiceClient(HTTPService):
    async def get_profile_picture(self, profile: ProfileClientRequest) -> bytes:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/render/profile",
                json={"context": profile.model_dump(mode="json")},
            )
            response.raise_for_status()
            logger.debug(
                "Ответ сервера рендеринга для пользователя: %s", profile.username
            )
            return response.content
