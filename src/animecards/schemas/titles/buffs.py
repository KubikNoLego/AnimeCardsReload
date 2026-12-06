from pydantic import BaseModel, ConfigDict


class TitleBuffs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time_skip: float = 0.0
    yen_boost: float = 0.0
    luck_boost: float = 0.0
    shiny_boost: float = 0.0
