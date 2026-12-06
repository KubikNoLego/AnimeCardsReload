from pathlib import Path

from pydantic import BaseModel

from animecards.database.models.paths import ASSETS_DIR

DEFAULT_AVATAR = ASSETS_DIR / "no_photo.jpg"


class ReferralQR(BaseModel):
    id: str
    avatar: Path = DEFAULT_AVATAR
    link: str
    username: str
