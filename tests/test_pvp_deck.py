"""Тесты PvP-колоды и постановки в очередь."""

import pytest
from conftest import create_card

from animecards.backend.exceptions import (
    AlreadyInQueueError,
    CardAlreadyInDeckError,
    CardNotOwnedError,
    EmptyDeckError,
    NotSeasonalCardError,
)
from animecards.backend.services.pvpservice import (
    PvPDeckService,
    PvPMatchmakingService,
)
from animecards.database.models.types import CardType


async def test_cannot_enqueue_with_empty_deck(sessionmaker, base_data) -> None:
    deck_service = PvPDeckService(sessionmaker)
    matchmaking = PvPMatchmakingService(sessionmaker)

    # Слоты создаются, но карт нет — поиск невозможен.
    decks = await deck_service.get_deck(1)
    assert len(decks) == 5
    assert all(deck.usercard is None for deck in decks)

    with pytest.raises(EmptyDeckError):
        await matchmaking.enqueue(1)


async def test_can_enqueue_with_one_card(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)

    deck_service = PvPDeckService(sessionmaker)
    matchmaking = PvPMatchmakingService(sessionmaker)

    await deck_service.set_card(1, 1)

    result = await matchmaking.enqueue(1)
    assert result.match is None
    assert result.queue is not None
    assert result.queue.player1_value == 100


async def test_can_enqueue_with_any_slot_combination(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)
        await create_card(session, card_id=2, user_id=1, rarity_id=3, value=300)
        await create_card(session, card_id=3, user_id=1, rarity_id=5, value=500)

    deck_service = PvPDeckService(sessionmaker)
    matchmaking = PvPMatchmakingService(sessionmaker)

    await deck_service.set_card(1, 1)
    await deck_service.set_card(1, 2)
    await deck_service.set_card(1, 3)

    result = await matchmaking.enqueue(1)
    assert result.queue is not None
    # Пустые слоты стоят 0: стоимость равна сумме заполненных.
    assert result.queue.player1_value == 900
    assert len(result.queue.player1_deck.cards) == 3


async def test_cannot_select_non_seasonal_card(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(
            session,
            card_id=1,
            user_id=1,
            rarity_id=1,
            value=100,
            card_type=CardType.STANDARD,
            name="standard-card",
        )

    deck_service = PvPDeckService(sessionmaker)

    with pytest.raises(NotSeasonalCardError):
        await deck_service.set_card(1, 1)


async def test_cannot_select_unowned_card(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=2, rarity_id=1, value=100)

    deck_service = PvPDeckService(sessionmaker)

    with pytest.raises(CardNotOwnedError):
        await deck_service.set_card(1, 1)


async def test_cannot_place_same_card_in_several_slots(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)

    with pytest.raises(CardAlreadyInDeckError):
        await deck_service.set_card(1, 1)


async def test_deck_value_and_empty_slots(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)
        await create_card(session, card_id=2, user_id=1, rarity_id=2, value=250)

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)
    await deck_service.set_card(1, 2)

    # Пустые слоты не добавляют стоимость.
    assert await deck_service.deck_value(1) == 350

    await deck_service.clear_slot(1, 1)
    assert await deck_service.deck_value(1) == 250


async def test_deck_snapshot_frozen_at_enqueue(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)
        await create_card(session, card_id=2, user_id=1, rarity_id=2, value=200)

    deck_service = PvPDeckService(sessionmaker)
    matchmaking = PvPMatchmakingService(sessionmaker)

    await deck_service.set_card(1, 1)
    result = await matchmaking.enqueue(1)
    assert result.queue is not None
    assert result.queue.player1_value == 100

    # Изменение колоды после постановки в очередь не меняет снимок.
    await deck_service.set_card(1, 2)
    assert await deck_service.deck_value(1) == 300

    async with sessionmaker.begin() as session:
        from animecards.database.repositories.pvp_repository import (
            PvPMatchQueueRepository,
        )

        queue = await PvPMatchQueueRepository(session).get_by_id(result.queue.id)
        assert queue.player1_value == 100
        assert len(queue.player1_deck.cards) == 1
        assert queue.player1_deck.cards[0].card_id == 1


async def test_cannot_be_in_two_queues(sessionmaker, base_data) -> None:
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)
        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=900)

    deck_service = PvPDeckService(sessionmaker)
    matchmaking = PvPMatchmakingService(sessionmaker)

    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)

    await matchmaking.enqueue(1)

    with pytest.raises(AlreadyInQueueError):
        await matchmaking.enqueue(1)


async def test_deck_unchanged_after_match(sessionmaker, base_data) -> None:
    """Карты не расходуются и не меняют стоимость после боя."""
    from sqlalchemy import select

    from animecards.database.models import UserCard

    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)
        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=200)

    deck_service = PvPDeckService(sessionmaker)
    matchmaking = PvPMatchmakingService(sessionmaker)

    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)
    await matchmaking.enqueue(2)  # матчится сразу с игроком 1

    decks = await deck_service.get_deck(1)
    assert decks[0].usercard_id == 1

    async with sessionmaker.begin() as session:
        usercard = await session.scalar(select(UserCard).where(UserCard.id == 1))
        assert usercard.quantity == 1

    assert await deck_service.deck_value(1) == 100
