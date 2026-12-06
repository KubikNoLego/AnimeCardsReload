from pydantic import BaseModel, Field


class PvPCardSnapshot(BaseModel):
    user_card_id: int
    card_id: int

    shiny: bool

    base_value: int
    final_value: int

    effects: list[dict] = Field(default_factory=list)


class PvPDeckSnapshot(BaseModel):
    cards: list[PvPCardSnapshot]
