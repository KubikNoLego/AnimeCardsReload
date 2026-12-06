from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from .snapshot import PvPCardSnapshot


class PvPRoundResult(BaseModel):
    rarity_id: int

    player1_card: PvPCardSnapshot
    player2_card: PvPCardSnapshot

    winner_id: int | None


class PvPResult(BaseModel):
    id: int
    season_id: int

    player1_id: int
    player2_id: int

    winner_id: int | None

    player1_score: int
    player2_score: int

    rounds: list[PvPRoundResult]

    created_at: datetime
    completed_at: datetime | None
