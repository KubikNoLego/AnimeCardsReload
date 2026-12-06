from pydantic import BaseModel, ConfigDict

from .rarity import RaritySchema
from .verse import VerseSchema


class CardSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: float
    name: str
    value: int
    shiny: bool
    icon: str | None = None
    verse: VerseSchema
    rarity: RaritySchema
