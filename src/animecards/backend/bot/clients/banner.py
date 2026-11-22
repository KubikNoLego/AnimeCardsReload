import logging
import httpx

from animecards.backend.bot.models.banner import OpenCardClientRequest
from animecards.backend.services.abstract import HTTPService



logger = logging.getLogger(__name__)


class BannerServiceClient(HTTPService):

    async def get_cards_picture(self, cards: OpenCardClientRequest) -> bytes:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/render/open_card",
                json={"context":cards.model_dump(mode="json")},
            )
            response.raise_for_status()
            logger.debug("Ответ сервера рендеринга для пользователя: %s", cards.user_id)
            return response.content
