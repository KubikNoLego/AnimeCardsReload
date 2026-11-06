from pathlib import Path

from animecards.database.models.paths import ASSETS_DIR

from pydantic import BaseModel


DEFAULT_AVATAR = ASSETS_DIR / "no_photo.jpg"


class ReferralQR(BaseModel):
    id: str
    avatar: Path = DEFAULT_AVATAR
    link: str
    username: str