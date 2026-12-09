from pydantic import BaseModel, ConfigDict, Field


class GachaConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    open_cost: int = Field(default=150, ge=0)
    title_open_cost: int = Field(default=50, ge=0)

    soft_pity: int = Field(default=80, ge=0)
    soft_step: float = Field(default=0.001, ge=0)

    pity_s: int = Field(default=10, ge=0)
    pity_sr: int = Field(default=30, ge=0)
    pity_ssr: int = Field(default=100, ge=0)

    # Идентификаторы редкостей, на которые срабатывают гарантии и soft pity.
    rarity_s: int = Field(default=3, ge=1)
    rarity_sr: int = Field(default=4, ge=1)
    rarity_ssr: int = Field(default=5, ge=1)

    shiny_chance: float = Field(default=0.1, ge=0, le=1)

    standard_banner_id: int = Field(default=1, ge=1)


GACHA_CONFIG = GachaConfig()
