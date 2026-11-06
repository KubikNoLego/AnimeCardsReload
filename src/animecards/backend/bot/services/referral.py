from pathlib import Path

from animecards.backend.bot.clients.referral import ReferralServiceClient
from animecards.backend.bot.models.referral import DEFAULT_AVATAR, ReferralQR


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
        return await self.client.get_qr_picture(request)