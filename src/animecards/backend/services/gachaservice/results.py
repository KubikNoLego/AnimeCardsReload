from pydantic import BaseModel, ConfigDict, Field

from animecards.backend.services.referralservice import ReferralReward
from animecards.database.models import Card


class CardResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    card: Card
    shiny: bool


class CardsResult(BaseModel):
    def __iter__(self):
        return iter((result.card, result.shiny) for result in self.cards)

    def __len__(self) -> int:
        return len(self.cards)

    def __bool__(self) -> bool:
        return bool(self.cards)

    model_config = ConfigDict(frozen=True)

    cards: tuple[CardResult, ...] = Field(default_factory=tuple)

    @property
    def total(self) -> int:
        return len(self.cards)


class GachaRewardResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    cards: CardsResult
    base_yens: int
    buff_yens: int
    referral_reward: ReferralReward | None = None

    @property
    def total_yens(self) -> int:
        return self.base_yens + self.buff_yens
