
from pathlib import Path

from animecards.database.models.paths import ASSETS_DIR

from pydantic import BaseModel

DEFAULT_AVATAR = ASSETS_DIR / "no_photo.jpg"


class CommonStats(BaseModel):
    balance: str
    collection_percentage: str
    collection_value: str
    shiny: str
    playtime: str


class SeasonStats(BaseModel):
    clan: str
    season_top: str
    win_loss: str


class ProfileClientRequest(BaseModel):
    id: str
    avatar: Path = DEFAULT_AVATAR
    username: str
    usertitle: str
    vip: bool
    season_title: str
    common_stats: CommonStats
    season_stats: SeasonStats
