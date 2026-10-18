
from pathlib import Path

from animecards.database.models.paths import ASSETS_DIR

from pydantic import BaseModel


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
    avatar: Path = ASSETS_DIR / "no_photo.jpg"
    username: str
    usertitle: str
    vip: bool
    background: str = ASSETS_DIR / "backgrounds" / "TracenAcademy.wepb"
    season_title: str
    common_stats: CommonStats
    season_stats: SeasonStats
