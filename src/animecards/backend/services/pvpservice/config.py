from pydantic import BaseModel, ConfigDict, Field


class PvPConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    valid_rarity_ids: tuple[int, ...] = (1, 2, 3, 4, 5)
    matchmaking_value_difference: int = Field(default=100, ge=0)
    rounds_per_match: int = Field(default=len(valid_rarity_ids), gt=0)


PVP_CONFIG = PvPConfig()
