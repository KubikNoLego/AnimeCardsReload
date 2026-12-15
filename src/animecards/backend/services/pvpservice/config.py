from pydantic import BaseModel, ConfigDict, Field

from animecards.schemas.pvp import ConsolationReward, RewardTier, YenReward


class MatchmakingConfig(BaseModel):
    """Параметры подбора соперника по стоимости колоды.

    Допустимая разница стоимостей растёт с временем ожидания:
    ``initial_difference + steps * growth_step``, но не более
    ``max_difference``.
    """

    model_config = ConfigDict(frozen=True)

    initial_difference: int = Field(default=100, ge=0)
    growth_step: int = Field(default=50, ge=0)
    growth_interval: int = Field(default=30, ge=1)
    max_difference: int = Field(default=1000, ge=0)

    #: Ограничение числа матчей за один проход фонового подбора.
    max_pairs_per_tick: int = Field(default=50, gt=0)

    def difference_for(self, waiting_seconds: int) -> int:
        steps = max(waiting_seconds, 0) // self.growth_interval
        return min(
            self.max_difference,
            self.initial_difference + steps * self.growth_step,
        )


class SeasonRewardsConfig(BaseModel):
    """Конфигурация сезонных наград.

    Состав наград задаётся для диапазона мест (``tiers``) и для
    утешительной награды (``consolation``). Изменение наград не требует
    правки механики рейтинга.
    """

    model_config = ConfigDict(frozen=True)

    tiers: tuple[RewardTier, ...] = ()
    consolation: ConsolationReward = Field(default_factory=ConsolationReward)

    #: Размер отображаемого сезонного рейтинга в интерфейсе.
    leaderboard_size: int = Field(default=20, ge=1)

    def tier_for_place(self, place: int) -> RewardTier | None:
        return next(
            (
                tier
                for tier in self.tiers
                if tier.first_place <= place <= tier.last_place
            ),
            None,
        )


DEFAULT_REWARD_TIERS: tuple[RewardTier, ...] = (
    RewardTier(first_place=1, last_place=1, rewards=[YenReward(amount=10000)]),
    RewardTier(first_place=2, last_place=3, rewards=[YenReward(amount=5000)]),
    RewardTier(first_place=4, last_place=10, rewards=[YenReward(amount=2500)]),
    RewardTier(first_place=11, last_place=50, rewards=[YenReward(amount=1000)]),
)

DEFAULT_CONSOLATION = ConsolationReward(
    min_wins=10,
    rewards=[YenReward(amount=500)],
)


class PvPConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    matchmaking: MatchmakingConfig = Field(default_factory=MatchmakingConfig)
    rewards: SeasonRewardsConfig = Field(
        default_factory=lambda: SeasonRewardsConfig(
            tiers=DEFAULT_REWARD_TIERS,
            consolation=DEFAULT_CONSOLATION,
        )
    )


PVP_CONFIG = PvPConfig()
