from datetime import datetime
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

if TYPE_CHECKING:
    from .effects import RoundEffect
    from .snapshot import PvPCardSnapshot


class PvPRoundResult(BaseModel):
    """Итог одного раунда матча: слот редкости, снимки карт и эффекты."""

    rarity_id: int
    rarity_name: str

    player1_card: PvPCardSnapshot | None
    player2_card: PvPCardSnapshot | None

    #: 1 или 2 — победитель раунда, ``None`` — ничья (в т.ч. два пустых слота).
    winner_player: Literal[1, 2] | None

    effects: list[RoundEffect]


class PvPResult(BaseModel):
    """Итог полного матча из пяти раундов."""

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
