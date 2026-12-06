from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..models.cards import UserCard
from ..models.pvp import (
    PvPDeck,
    PvpMatch,
    PvPMatchQueue,
    PvpMatchRound,
)
from .base import Repository


class PvPDeckRepository(Repository):
    model = PvPDeck

    async def get_by_id(self, deck_id: int) -> PvPDeck | None:
        return await self.session.scalar(
            select(self.model)
            .where(self.model.id == deck_id)
            .options(selectinload(self.model.usercard))
        )

    async def get_by_user_and_rarity(
        self,
        user_id: int,
        rarity_id: int,
    ) -> PvPDeck | None:
        return await self.session.scalar(
            select(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.rarity_id == rarity_id,
            )
            .options(selectinload(self.model.usercard))
        )

    async def get_by_user_card(
        self,
        usercard_id: int,
    ) -> PvPDeck | None:
        return await self.session.scalar(
            select(self.model).where(self.model.usercard_id == usercard_id)
        )

    async def get_user_deck(self, user_id: int) -> list[PvPDeck]:
        result = await self.session.scalars(
            select(self.model)
            .where(self.model.user_id == user_id)
            .options(
                selectinload(self.model.usercard).selectinload(UserCard.card),
                selectinload(self.model.rarity),
            )
        )
        return list(result.all())

    async def create(
        self,
        user_id: int,
        rarity_id: int,
        usercard_id: int | None = None,
    ) -> PvPDeck:
        deck = self.model(
            user_id=user_id,
            rarity_id=rarity_id,
            usercard_id=usercard_id,
        )

        self.session.add(deck)
        await self.session.flush()

        return deck

    async def set_card(
        self,
        user_id: int,
        rarity_id: int,
        usercard_id: int | None,
    ) -> PvPDeck | None:
        deck = await self.get_by_user_and_rarity(user_id, rarity_id)

        if deck is None:
            return None

        deck.usercard_id = usercard_id

        await self.session.flush()
        return deck

    async def delete_by_user(self, user_id: int) -> None:
        decks = await self.get_user_deck(user_id)

        for deck in decks:
            await self.session.delete(deck)

        await self.session.flush()


class PvPMatchQueueRepository(Repository):
    model = PvPMatchQueue

    async def get_by_id(
        self,
        queue_id: int,
    ) -> PvPMatchQueue | None:
        return await self.session.scalar(
            select(self.model).where(self.model.id == queue_id)
        )

    async def get_by_player(
        self,
        player_id: int,
    ) -> PvPMatchQueue | None:
        return await self.session.scalar(
            select(self.model).where(
                self.model.player1_id == player_id,
                self.model.player2_id.is_(None),
            )
        )

    async def get_opponent(
        self,
        season_id: int,
        player_id: int,
        player_value: int,
        difference: int,
    ) -> PvPMatchQueue | None:
        """Находит ожидающего игрока с наиболее близкой стоимостью колоды."""

        return await self.session.scalar(
            select(self.model)
            .where(
                self.model.season_id == season_id,
                self.model.player1_id != player_id,
                self.model.player2_id.is_(None),
                self.model.player1_value.between(
                    player_value - difference,
                    player_value + difference,
                ),
            )
            .order_by(func.abs(self.model.player1_value - player_value))
            .limit(1)
            .with_for_update(skip_locked=True)
        )

    async def create(
        self,
        season_id: int,
        player_id: int,
        player_value: int,
        player_deck: list,
    ) -> PvPMatchQueue:
        queue = self.model(
            season_id=season_id,
            player1_id=player_id,
            player1_value=player_value,
            player1_deck=player_deck,
        )

        self.session.add(queue)
        await self.session.flush()

        return queue

    async def set_opponent(
        self,
        queue: PvPMatchQueue,
        player_id: int,
        player_value: int,
        player_deck: list,
    ) -> PvPMatchQueue:
        queue.player2_id = player_id
        queue.player2_value = player_value
        queue.player2_deck = player_deck

        await self.session.flush()
        return queue

    async def delete(self, queue: PvPMatchQueue) -> None:
        await self.session.delete(queue)
        await self.session.flush()

    async def delete_by_player(self, player_id: int) -> None:
        queue = await self.get_by_player(player_id)

        if queue is not None:
            await self.delete(queue)


class PvpMatchRepository(Repository):
    model = PvpMatch

    async def get_by_id(self, match_id: int) -> PvpMatch | None:
        return await self.session.scalar(
            select(self.model).where(self.model.id == match_id)
        )

    async def get_with_rounds(
        self,
        match_id: int,
    ) -> PvpMatch | None:
        return await self.session.scalar(
            select(self.model)
            .where(self.model.id == match_id)
            .options(selectinload(self.model.rounds))
        )

    async def get_user_matches(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> list[PvpMatch]:
        result = await self.session.scalars(
            select(self.model)
            .where(
                (self.model.player1_id == user_id) | (self.model.player2_id == user_id)
            )
            .order_by(self.model.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(result.all())

    async def create(
        self,
        season_id: int,
        player1_id: int,
        player2_id: int,
    ) -> PvpMatch:
        match = self.model(
            season_id=season_id,
            player1_id=player1_id,
            player2_id=player2_id,
        )

        self.session.add(match)
        await self.session.flush()

        return match

    async def finish(
        self,
        match: PvpMatch,
        player1_score: int,
        player2_score: int,
        winner_id: int | None,
    ) -> PvpMatch:
        match.player1_score = player1_score
        match.player2_score = player2_score
        match.winner_id = winner_id
        match.completed_at = func.now()

        await self.session.flush()
        return match


class PvpMatchRoundRepository(Repository):
    model = PvpMatchRound

    async def get_by_id(
        self,
        round_id: int,
    ) -> PvpMatchRound | None:
        return await self.session.scalar(
            select(self.model).where(self.model.id == round_id)
        )

    async def get_by_match_and_rarity(
        self,
        match_id: int,
        rarity_id: int,
    ) -> PvpMatchRound | None:
        return await self.session.scalar(
            select(self.model).where(
                self.model.match_id == match_id,
                self.model.rarity_id == rarity_id,
            )
        )

    async def get_match_rounds(
        self,
        match_id: int,
    ) -> list[PvpMatchRound]:
        result = await self.session.scalars(
            select(self.model)
            .where(self.model.match_id == match_id)
            .order_by(self.model.rarity_id)
        )

        return list(result.all())

    async def create(
        self,
        match_id: int,
        rarity_id: int,
        player1_card,
        player2_card,
    ) -> PvpMatchRound:
        round_ = self.model(
            match_id=match_id,
            rarity_id=rarity_id,
            player1_card=player1_card,
            player2_card=player2_card,
        )

        self.session.add(round_)
        await self.session.flush()

        return round_

    async def create_many(
        self,
        rounds: Sequence[PvpMatchRound],
    ) -> list[PvpMatchRound]:
        self.session.add_all(rounds)
        await self.session.flush()

        return list(rounds)
