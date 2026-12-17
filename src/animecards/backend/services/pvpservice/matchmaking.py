"""PvP-очередь: постановка в очередь, подбор соперника и завершение матчей."""

import logging
import random
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.exceptions import (
    AlreadyInQueueError,
    EmptyDeckError,
    NoActiveSeasonError,
    NotInQueueError,
)
from animecards.database.models.cards import Card
from animecards.database.models.pvp import PvpMatch, PvPMatchQueue, PvpMatchRound
from animecards.database.models.users import User
from animecards.database.repositories.pvp_repository import (
    PvPMatchQueueRepository,
    PvpMatchRepository,
    PvpMatchRoundRepository,
)
from animecards.database.repositories.rarity_repository import RarityRepository
from animecards.database.repositories.season_repository import (
    SeasonRepository,
    UserSeasonRepository,
)
from animecards.schemas.pvp import (
    CardEffectConfig,
    PvPDeckSnapshot,
    RoundEffectLog,
)

from ..abstract import Service
from .battle import BattleEngine, compute_match_score
from .config import PVP_CONFIG
from .deck import build_deck_snapshot, ensure_deck

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class FinishedMatch:
    """Завершённый матч с данными, достаточными для уведомления игроков."""

    match_id: int
    season_id: int

    player1_id: int
    player2_id: int
    player1_name: str
    player2_name: str

    winner_id: int | None
    player1_score: int
    player2_score: int

    rounds: list[PvpMatchRound] = field(default_factory=list)


@dataclass(slots=True)
class EnqueueResult:
    """Результат постановки в очередь.

    ``match`` заполнен, если соперник нашёлся сразу; иначе игрок
    остаётся в очереди (``queue``).
    """

    queue: PvPMatchQueue | None
    match: FinishedMatch | None


def _waited_seconds(row: PvPMatchQueue) -> int:
    """Сколько секунд игрок ожидает соперника (нормализует тайм-зоны)."""
    created = row.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return max(int((datetime.now(UTC) - created).total_seconds()), 0)


class PvPMatchmakingService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
    ) -> None:
        super().__init__(sessionmaker)
        self._rng = random.Random()

    async def is_in_queue(self, user_id: int) -> bool:
        async with self.session() as session:
            return (
                await PvPMatchQueueRepository(session).get_by_player(user_id)
                is not None
            )

    async def enqueue(self, user_id: int) -> EnqueueResult:
        """Ставит игрока в очередь и сразу пытается найти соперника."""
        async with self.session() as session:
            season = await SeasonRepository(session).get_active()
            if season is None:
                raise NoActiveSeasonError()

            queue_repo = PvPMatchQueueRepository(session)

            if await queue_repo.get_by_player(user_id) is not None:
                raise AlreadyInQueueError()

            decks = await ensure_deck(session, user_id)
            snapshot = build_deck_snapshot(decks)

            if not snapshot.cards:
                raise EmptyDeckError()

            try:
                queue = await queue_repo.create(
                    season.id, user_id, snapshot.value, snapshot
                )
            except IntegrityError as exc:
                # Частичный уникальный индекс не позволит игроку
                # занять два активных поиска одновременно.
                logger.debug("Повторная постановка в очередь: user=%s", user_id)
                raise AlreadyInQueueError() from exc

            opponent = await queue_repo.get_opponent(
                season.id,
                user_id,
                snapshot.value,
                PVP_CONFIG.matchmaking.initial_difference,
            )
            if opponent is None:
                logger.info(
                    "PvP-очередь: игрок %s ожидает соперника (стоимость=%s)",
                    user_id,
                    snapshot.value,
                )
                return EnqueueResult(queue=queue, match=None)

            finished = await self._try_complete(session, season.id, queue, opponent)
            return EnqueueResult(queue=None, match=finished)

    async def cancel(self, user_id: int) -> None:
        """Отменяет поиск соперника."""
        async with self.session() as session:
            queue_repo = PvPMatchQueueRepository(session)
            queue = await queue_repo.get_by_player(user_id)

            if queue is None:
                raise NotInQueueError()

            await queue_repo.delete(queue)
            logger.info("PvP-очередь: поиск отменён игроком %s", user_id)

    async def process_queue(self) -> list[FinishedMatch]:
        """Подбирает пары из очереди и завершает найденные матчи.

        Допустимая разница стоимостей растёт с временем ожидания
        старейшего поиска. Вызывается фоновой задачей периодический
        повтор этого метода идемпотентен: уже спаренные строки удаляются
        из очереди и не обрабатываются повторно.
        """
        finished: list[FinishedMatch] = []

        async with self.session() as session:
            season = await SeasonRepository(session).get_active()
            if season is None:
                return finished

            queue_repo = PvPMatchQueueRepository(session)
            waiting = await queue_repo.get_waiting(season.id)
            if not waiting:
                return finished

            difference = PVP_CONFIG.matchmaking.difference_for(
                _waited_seconds(waiting[0])
            )

            for row in waiting:
                if len(finished) >= PVP_CONFIG.matchmaking.max_pairs_per_tick:
                    break

                opponent = await queue_repo.get_opponent(
                    season.id,
                    row.player1_id,
                    row.player1_value,
                    difference,
                )
                if opponent is None:
                    continue

                match = await self._try_complete(session, season.id, row, opponent)
                if match is not None:
                    finished.append(match)

        return finished

    async def _try_complete(
        self,
        session: AsyncSession,
        season_id: int,
        row1: PvPMatchQueue,
        row2: PvPMatchQueue,
    ) -> FinishedMatch | None:
        """Атомарно завершает пару; ``None`` — пару уже заняли или ошибка."""
        try:
            async with session.begin_nested():
                queue_repo = PvPMatchQueueRepository(session)

                if not await queue_repo.claim_pair(row1, row2):
                    logger.debug(
                        "PvP-очередь: пара %s/%s уже занята другим обработчиком",
                        row1.id,
                        row2.id,
                    )
                    return None

                return await self._create_and_finish_match(
                    session, season_id, row1, row2
                )
        except Exception:
            logger.exception(
                "PvP-очередь: ошибка завершения пары %s/%s", row1.id, row2.id
            )
            return None

    async def _create_and_finish_match(
        self,
        session: AsyncSession,
        season_id: int,
        row1: PvPMatchQueue,
        row2: PvPMatchQueue,
    ) -> FinishedMatch:
        """Создаёт матч из зафиксированных снимков колод и завершает его."""
        deck1 = row1.player1_deck
        deck2 = row2.player1_deck

        match_repo = PvpMatchRepository(session)
        round_repo = PvpMatchRoundRepository(session)

        match = await match_repo.create(season_id, row1.player1_id, row2.player1_id)

        effects1, effects2 = await self._load_card_effects(session, deck1, deck2)

        rarities = [
            (rarity.id, rarity.name)
            for rarity in await RarityRepository(session).list_all()
        ]

        engine = BattleEngine(rng=self._rng)
        results = engine.simulate_match(deck1, deck2, rarities, effects1, effects2)

        rounds: list[PvpMatchRound] = []
        for result in results:
            rounds.append(
                await round_repo.create(
                    match.id,
                    result.rarity_id,
                    result.rarity_name,
                    result.player1,
                    result.player2,
                    result.winner_player,
                    RoundEffectLog(effects=result.effects),
                )
            )

        score1, score2 = compute_match_score(results)

        if score1 > score2:
            winner_id = row1.player1_id
        elif score2 > score1:
            winner_id = row2.player1_id
        else:
            winner_id = None

        await match_repo.finish(match, score1, score2, winner_id)

        if winner_id is not None:
            await self._register_win(session, winner_id, season_id)

        await PvPMatchQueueRepository(session).delete(row1)
        await PvPMatchQueueRepository(session).delete(row2)

        logger.info(
            "PvP-матч завершён: match=%s season=%s players=%s/%s score=%s:%s winner=%s",
            match.id,
            season_id,
            row1.player1_id,
            row2.player1_id,
            score1,
            score2,
            winner_id,
        )

        return await self._build_finished_match(session, match, row1, row2, rounds)

    async def _build_finished_match(
        self,
        session: AsyncSession,
        match: PvpMatch,
        row1: PvPMatchQueue,
        row2: PvPMatchQueue,
        rounds: list[PvpMatchRound],
    ) -> FinishedMatch:
        users = await session.scalars(
            select(User).where(User.id.in_([row1.player1_id, row2.player1_id]))
        )
        names = {user.id: user.name for user in users}

        return FinishedMatch(
            match_id=match.id,
            season_id=match.season_id,
            player1_id=row1.player1_id,
            player2_id=row2.player1_id,
            player1_name=names.get(row1.player1_id, "?"),
            player2_name=names.get(row2.player1_id, "?"),
            winner_id=match.winner_id,
            player1_score=match.player1_score,
            player2_score=match.player2_score,
            rounds=rounds,
        )

    @staticmethod
    async def _load_card_effects(
        session: AsyncSession,
        deck1: PvPDeckSnapshot,
        deck2: PvPDeckSnapshot,
    ) -> tuple[dict[int, CardEffectConfig], dict[int, CardEffectConfig]]:
        """Загружает конфигурации умений карт обеих колод по ``card_id``.

        Умение активно только на shiny-экземпляре карты, если карта вообще
        может быть shiny (имеет shiny-версию); для карт без shiny-версии
        умение работает всегда. Shiny берётся из снимка колоды (фиксируется
        при постановке в очередь).
        """
        card_ids = {card.card_id for card in [*deck1.cards, *deck2.cards]}
        if not card_ids:
            return {}, {}

        cards = await session.scalars(select(Card).where(Card.id.in_(card_ids)))

        shiny1 = {card.card_id: card.shiny for card in deck1.cards}
        shiny2 = {card.card_id: card.shiny for card in deck2.cards}

        effects1: dict[int, CardEffectConfig] = {}
        effects2: dict[int, CardEffectConfig] = {}

        for card in cards:
            if card.ability is None:
                continue
            if card.id in shiny1 and card.is_ability_available(shiny1[card.id]):
                effects1[card.id] = card.ability.effect
            if card.id in shiny2 and card.is_ability_available(shiny2[card.id]):
                effects2[card.id] = card.ability.effect

        return effects1, effects2

    @staticmethod
    async def _register_win(
        session: AsyncSession, user_id: int, season_id: int
    ) -> None:
        """Учитывает победу в сезонной статистике и общем счётчике."""
        await UserSeasonRepository(session).add_stats(user_id, season_id, wins=1)
        await session.execute(
            update(User).where(User.id == user_id).values(wins=User.wins + 1)
        )
