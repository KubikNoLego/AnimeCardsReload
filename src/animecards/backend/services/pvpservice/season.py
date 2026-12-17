"""Сезонный рейтинг PvP и завершение сезона с выдачей наград."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.services.referralservice import (
    ReferralReward,
    ReferralService,
)
from animecards.backend.services.userservice import UserService
from animecards.database.models.cards import Card, UserCard
from animecards.database.models.season_results import SeasonResult
from animecards.database.models.seasons import Season
from animecards.database.models.users import User, UserSeason
from animecards.database.repositories.item_repository import (
    ItemRepository,
    UserItemRepository,
)
from animecards.database.repositories.season_repository import (
    SeasonRepository,
    UserSeasonRepository,
)
from animecards.database.repositories.season_result_repository import (
    SeasonResultRepository,
)
from animecards.schemas.pvp import (
    CardReward,
    ItemReward,
    RewardCardSnapshot,
    RewardItemSnapshot,
    SeasonRewardItem,
    SeasonRewardSummary,
    YenReward,
    reward_yen_value,
)

from ..abstract import Service
from .config import PVP_CONFIG, SeasonRewardsConfig

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class RewardGroup:
    """Группа игроков с одинаковым количеством побед (делят место)."""

    wins: int
    place: int
    entries: list[UserSeason] = field(default_factory=list)


@dataclass(slots=True)
class RewardGrant:
    """Внутренний план выдачи наград игроку за сезон."""

    yen: int = 0
    cards: list[int] = field(default_factory=list)
    items: list[tuple[str, int]] = field(default_factory=list)


def compute_places(entries: list[UserSeason]) -> list[tuple[UserSeason, int]]:
    """Места в системе занятых мест с пропуском следующего («1224»).

    Рейтинг сортируется исключительно по количеству побед; при равенстве
    игроки делят одно место, дополнительные показатели не используются.
    ``entries`` должны быть отсортированы по убыванию побед.
    """
    placed: list[tuple[UserSeason, int]] = []
    place = 1

    for index, entry in enumerate(entries):
        if index > 0 and entry.wins != entries[index - 1].wins:
            place = index + 1
        placed.append((entry, place))

    return placed


def group_by_wins(entries: list[UserSeason]) -> list[RewardGroup]:
    """Группирует отсортированных игроков по равному количеству побед."""
    groups: list[RewardGroup] = []

    for entry, place in compute_places(entries):
        if groups and groups[-1].wins == entry.wins:
            groups[-1].entries.append(entry)
        else:
            groups.append(RewardGroup(wins=entry.wins, place=place, entries=[entry]))

    return groups


def _position_value(
    place: int,
    wins: int,
    config: SeasonRewardsConfig,
) -> int:
    """Денежная стоимость награды за конкретную позицию.

    Позиция внутри наградного диапазона берётся из соответствующего
    тира; позиция ниже порогов даёт утешительную награду только при
    достаточном количестве побед.
    """
    return sum(
        reward_yen_value(reward) for reward in _actual_rewards(place, wins, config)
    )


def _actual_rewards(
    place: int,
    wins: int,
    config: SeasonRewardsConfig,
) -> list[SeasonRewardItem]:
    """Награды в натуре для игрока, не делящего место (одиночное место)."""
    tier = config.tier_for_place(place)

    if tier is not None:
        return tier.rewards
    if wins >= config.consolation.min_wins:
        return config.consolation.rewards
    return []


class PvPSeasonService(Service):
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        super().__init__(sessionmaker)
        self.referral_service = ReferralService(
            sessionmaker,
            UserService(sessionmaker),
        )

    async def get_active_season(self) -> Season | None:
        async with self.session() as session:
            return await SeasonRepository(session).get_active()

    async def get_user_wins(
        self,
        user_id: int,
        season_id: int | None = None,
    ) -> int:
        """Количество побед игрока в сезоне (по умолчанию — активном)."""
        async with self.session() as session:
            if season_id is None:
                season = await SeasonRepository(session).get_active()
                season_id = season.id if season is not None else None

            if season_id is None:
                return 0

            entry = await UserSeasonRepository(session).find_season(user_id, season_id)
            return entry.wins if entry is not None else 0

    async def get_leaderboard(
        self,
        season_id: int | None = None,
        limit: int | None = None,
    ) -> list[tuple[UserSeason, int]]:
        """Рейтинг сезона с местами: пары ``(UserSeason, место)``."""
        async with self.session() as session:
            if season_id is None:
                season = await SeasonRepository(session).get_active()
                season_id = season.id if season is not None else None

            if season_id is None:
                return []

            entries = await UserSeasonRepository(session).leaderboard(season_id)
            placed = compute_places(entries)

            if limit is not None:
                placed = placed[:limit]

            return placed

    async def get_latest_completed_season(
        self,
    ) -> tuple[Season, list[SeasonResult]] | None:
        """Последний завершённый сезон с его итоговой таблицей."""
        async with self.session() as session:
            season = await SeasonRepository(session).get_latest_finished()
            if season is None:
                return None

            results = await SeasonResultRepository(session).get_by_season(season.id)
            return season, results

    async def finish_expired_seasons(
        self,
        on_date=None,
        on_referral_reward: Callable[[ReferralReward], None] | None = None,
    ) -> list[int]:
        """Завершает все истёкшие сезоны, ещё не обработанные.

        Возвращает id фактически обработанных сезонов (повторный
        запуск идемпотентен и ничего не выдаёт повторно).
        """
        async with self.session() as session:
            expired = await SeasonRepository(session).list_unfinished_ended(on_date)

        finished_ids: list[int] = []
        for season in expired:
            if await self.finalize_season(
                season.id,
                on_referral_reward=on_referral_reward,
            ):
                finished_ids.append(season.id)

        return finished_ids

    async def get_user_place(
        self,
        season_id: int,
        user_id: int,
    ) -> tuple[int, int] | None:
        """``(место, победы)`` игрока в рейтинге сезона или ``None``."""
        async with self.session() as session:
            entries = await UserSeasonRepository(session).leaderboard(season_id)

            for entry, place in compute_places(entries):
                if entry.user_id == user_id:
                    return place, entry.wins

            return None

    async def finalize_season(
        self,
        season_id: int,
        on_referral_reward: Callable[[ReferralReward], None] | None = None,
    ) -> bool:
        """Завершает сезон: фиксирует итоговую таблицу и выдаёт награды.

        Защита от повторного выполнения: условный UPDATE
        ``seasons.finished_at`` срабатывает только один раз; записи
        итоговой таблицы создаются в той же транзакции, что и выдача
        наград. Повторный вызов возвращает ``False`` и ничего не меняет.

        ``on_referral_reward`` вызывается после фиксации транзакции для
        каждого приглашённого игрока, достигшего реферальной цели.
        """
        referral_rewards: list[ReferralReward] = []

        async with self.session() as session:
            if not await SeasonRepository(session).mark_finished(season_id):
                logger.info(
                    "Сезон %s уже завершён — повторное завершение пропущено",
                    season_id,
                )
                return False

            entries = await UserSeasonRepository(session).leaderboard(season_id)

            results: list[SeasonResult] = []
            grants: list[tuple[int, RewardGrant]] = []

            for group in group_by_wins(entries):
                group_results, group_grants = self._compute_group_rewards(group)
                results.extend(group_results)
                grants.extend(group_grants)

            card_names = await self._load_card_names(session, results)

            now = datetime.now(UTC)
            for result in results:
                result.awarded = True
                result.awarded_at = now
                self._fill_card_snapshots(result, card_names)

            await SeasonResultRepository(session).bulk_create(results)

            for user_id, grant in grants:
                await self._grant(session, user_id, grant)

                # Сезонные награды меняют коллекцию — проверяем
                # реферальную цель в той же транзакции.
                if grant.cards:
                    reward = await self.referral_service.check_referral_progress(
                        session,
                        user_id,
                    )
                    if reward is not None:
                        referral_rewards.append(reward)

            logger.info(
                "Сезон %s завершён: участников=%s наград=%s",
                season_id,
                len(entries),
                len(results),
            )

        # Транзакция зафиксирована — можно уведомлять о наградах.
        if on_referral_reward is not None:
            for reward in referral_rewards:
                on_referral_reward(reward)

        return True

    def _compute_group_rewards(
        self,
        group: RewardGroup,
    ) -> tuple[list[SeasonResult], list[tuple[int, RewardGrant]]]:
        """Считает награды для группы игроков с равным количеством побед.

        Одиночное место получает награды в натуре; группа делящих место
        игроков получает общий фонд (сумма наград всех занятых позиций,
        эксклюзивные карты — в денежном эквиваленте), поделённый поровну
        с предсказуемым распределением остатка.
        """
        config = PVP_CONFIG.rewards
        count = len(group.entries)

        results: list[SeasonResult] = []
        grants: list[tuple[int, RewardGrant]] = []

        if count == 1:
            entry = group.entries[0]
            rewards = _actual_rewards(group.place, group.wins, config)

            yen = sum(
                reward.amount for reward in rewards if isinstance(reward, YenReward)
            )
            cards = [reward for reward in rewards if isinstance(reward, CardReward)]
            items = [reward for reward in rewards if isinstance(reward, ItemReward)]

            results.append(
                SeasonResult(
                    season_id=entry.season_id,
                    user_id=entry.user_id,
                    place=group.place,
                    wins=group.wins,
                    reward=SeasonRewardSummary(
                        yen=yen,
                        cards=[
                            RewardCardSnapshot(card_id=reward.card_id, card_name="")
                            for reward in cards
                        ],
                        items=[
                            RewardItemSnapshot(code=item.code, amount=item.amount)
                            for item in items
                        ],
                    ),
                )
            )
            grants.append(
                (
                    entry.user_id,
                    RewardGrant(
                        yen=yen,
                        cards=[reward.card_id for reward in cards],
                        items=[(reward.code, reward.amount) for reward in items],
                    ),
                )
            )
            return results, grants

        # Группа делящих место: все фиксируют общее место R, но призовой
        # фонд складывается из наград всех занятых позиций R..R+N-1.
        pool = sum(
            _position_value(group.place + offset, group.wins, config)
            for offset in range(count)
        )
        base, remainder = divmod(pool, count)

        for index, entry in enumerate(group.entries):
            share = base + (1 if index < remainder else 0)

            results.append(
                SeasonResult(
                    season_id=entry.season_id,
                    user_id=entry.user_id,
                    place=group.place,
                    wins=group.wins,
                    reward=SeasonRewardSummary(yen=share),
                )
            )
            grants.append((entry.user_id, RewardGrant(yen=share)))

        return results, grants

    @staticmethod
    async def _load_card_names(session, results: list[SeasonResult]) -> dict[int, str]:
        card_ids = {
            reward.card_id for result in results for reward in result.reward.cards
        }
        if not card_ids:
            return {}

        cards = await session.scalars(select(Card).where(Card.id.in_(card_ids)))
        return {card.id: card.name for card in cards}

    @staticmethod
    def _fill_card_snapshots(
        result: SeasonResult,
        card_names: dict[int, str],
    ) -> None:
        """Дополняет сводку награды снимками имён карт."""
        if not result.reward.cards:
            return

        result.reward.cards = [
            RewardCardSnapshot(
                card_id=reward.card_id,
                card_name=card_names.get(reward.card_id, f"карта #{reward.card_id}"),
            )
            for reward in result.reward.cards
        ]

    @staticmethod
    async def _grant(session, user_id: int, grant: RewardGrant) -> None:
        """Выдаёт награды игрока в текущей транзакции."""
        if grant.yen > 0:
            await session.execute(
                update(User)
                .where(User.id == user_id)
                .values(balance=User.balance + grant.yen)
            )

        for card_id in grant.cards:
            existing = await session.scalar(
                select(UserCard).where(
                    UserCard.user_id == user_id,
                    UserCard.card_id == card_id,
                )
            )
            if existing is not None:
                existing.quantity += 1
            else:
                session.add(
                    UserCard(
                        user_id=user_id,
                        card_id=card_id,
                        quantity=1,
                        shiny=False,
                    )
                )

        for code, amount in grant.items:
            item = await ItemRepository(session).find_by_code(code)
            if item is None:
                logger.warning(
                    "Сезонная награда: предмет %r не найден (user=%s)",
                    code,
                    user_id,
                )
                continue

            await UserItemRepository(session).add_amount(user_id, item.id, amount)
