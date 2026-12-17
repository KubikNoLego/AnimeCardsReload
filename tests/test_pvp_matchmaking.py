"""Тесты очереди, подбора соперника и завершения матчей."""

from datetime import UTC, datetime, timedelta

from conftest import create_card
from sqlalchemy import select

from animecards.backend.exceptions import (
    NotInQueueError,
)
from animecards.backend.services.pvpservice import (
    PvPDeckService,
    PvPMatchmakingService,
)
from animecards.database.models import (
    Card,
    CardAbility,
    PvpMatch,
    User,
    UserCard,
    UserSeason,
)
from animecards.database.repositories.pvp_repository import (
    PvPMatchQueueRepository,
)
from animecards.schemas.pvp import CardEffectConfig, PvPDeckSnapshot


async def _setup_decks(sessionmaker, value1: int, value2: int) -> None:
    """Колоды игроков 1 и 2 с заданными стоимостьми в слоте редкости 1."""
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=value1)
        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=value2)

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)


async def _setup_close_decks(sessionmaker) -> None:
    """Колоды в пределах начального допуска (100) — матч сразу при enqueue."""
    await _setup_decks(sessionmaker, 500, 550)


async def _setup_far_decks(sessionmaker) -> None:
    """Колоды вне начального допуска — матчатся только после роста допуска."""
    await _setup_decks(sessionmaker, 500, 650)


async def test_opponent_matched_by_closest_value(sessionmaker, base_data) -> None:
    await _setup_close_decks(sessionmaker)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    match = result.match

    # Игрок, вставший в очередь последним, становится player1 матча.
    assert match.player1_id == 2
    assert match.player2_id == 1
    # 550 > 500 в слоте редкости 1 — победа player1 (игрок 2).
    assert match.winner_id == 2
    assert match.player1_score == 1
    assert match.player2_score == 0
    assert len(match.rounds) == 5

    # Строки очереди удалены после матча.
    async with sessionmaker() as session:
        queue_repo = PvPMatchQueueRepository(session)
        assert await queue_repo.get_by_player(1) is None
        assert await queue_repo.get_by_player(2) is None


async def test_no_match_across_seasons(sessionmaker, base_data) -> None:
    """Игрока нельзя подобрать из другого сезона."""
    await _setup_far_decks(sessionmaker)

    async with sessionmaker.begin() as session:
        queue_repo = PvPMatchQueueRepository(session)

        deck1 = PvPDeckSnapshot(cards=[])
        # Записи в разных сезонах.
        await queue_repo.create(base_data["season_id"], 1, 500, deck1)
        await queue_repo.create(base_data["other_season_id"], 2, 650, deck1)

    matchmaking = PvPMatchmakingService(sessionmaker)
    finished = await matchmaking.process_queue()

    assert finished == []

    async with sessionmaker() as session:
        matches = list((await session.scalars(select(PvpMatch))).all())
        assert matches == []


async def test_player_cannot_be_in_several_matches(sessionmaker, base_data) -> None:
    """Один игрок не может одновременно попасть в несколько матчей."""
    await _setup_close_decks(sessionmaker)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)

    # Игрок 2 матчится с игроком 1; третий игрок не может быть
    # подобран к уже сыгранному матчу — очередь пуста.
    result = await matchmaking.enqueue(2)
    assert result.match is not None

    async with sessionmaker() as session:
        queue_repo = PvPMatchQueueRepository(session)
        assert await queue_repo.get_by_player(1) is None
        assert await queue_repo.get_by_player(2) is None

    # Повторная постановка того же игрока возможна только после отмены/матча.
    await matchmaking.enqueue(1)
    async with sessionmaker() as session:
        queue_repo = PvPMatchQueueRepository(session)
        assert await queue_repo.get_by_player(1) is not None


async def test_parallel_processing_creates_no_duplicate_matches(
    sessionmaker, base_data
) -> None:
    """Параллельные вызовы подбора не создают дублирующиеся матчи."""
    await _setup_far_decks(sessionmaker)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    await matchmaking.enqueue(2)

    # Разница 150 больше начального допуска (100): матчится только
    # после роста допуска от времени ожидания.
    async with sessionmaker.begin() as session:
        queue_repo = PvPMatchQueueRepository(session)
        rows = await queue_repo.get_waiting(base_data["season_id"])
        past = datetime.now(UTC) - timedelta(seconds=61)
        for row in rows:
            row.created_at = past
        await session.flush()

    first = await matchmaking.process_queue()
    second = await matchmaking.process_queue()

    assert len(first) == 1
    assert second == []

    async with sessionmaker() as session:
        matches = list((await session.scalars(select(PvpMatch))).all())
        assert len(matches) == 1


async def test_claim_pair_prevents_double_claim(sessionmaker, base_data) -> None:
    """Атомарная отметка пары: повторная попытка не проходит."""
    await _setup_far_decks(sessionmaker)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    await matchmaking.enqueue(2)

    async with sessionmaker.begin() as session:
        queue_repo = PvPMatchQueueRepository(session)
        rows = await queue_repo.get_waiting(base_data["season_id"])
        assert len(rows) == 2

        row1, row2 = rows
        assert await queue_repo.claim_pair(row1, row2) is True
        # Повторный claim той же пары — пара уже занята.
        assert await queue_repo.claim_pair(row1, row2) is False


async def test_cancel_removes_from_queue(sessionmaker, base_data) -> None:
    await _setup_far_decks(sessionmaker)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    assert await matchmaking.is_in_queue(1) is True

    await matchmaking.cancel(1)
    assert await matchmaking.is_in_queue(1) is False

    try:
        await matchmaking.cancel(1)
    except NotInQueueError:
        pass
    else:
        raise AssertionError("Ожидался NotInQueueError")


async def test_match_updates_season_stats(sessionmaker, base_data) -> None:
    """Победа учитывается в сезонной статистике и общем счётчике."""
    await _setup_close_decks(sessionmaker)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    assert result.match.winner_id == 2

    async with sessionmaker() as session:
        winner_stats = await session.scalar(
            select(UserSeason).where(
                UserSeason.user_id == 2,
                UserSeason.season_id == base_data["season_id"],
            )
        )
        loser_stats = await session.scalar(
            select(UserSeason).where(
                UserSeason.user_id == 1,
                UserSeason.season_id == base_data["season_id"],
            )
        )
        winner = await session.scalar(select(User).where(User.id == 2))
        loser = await session.scalar(select(User).where(User.id == 1))

        assert winner_stats.wins == 1
        assert loser_stats is None or loser_stats.wins == 0
        assert winner.wins == 1
        assert loser.wins == 0


async def test_abilities_do_not_change_collection(sessionmaker, base_data) -> None:
    """Умения меняют только боевую стоимость в матче, не коллекцию."""
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=1000)
        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=900)

        ability = CardAbility(
            id=1,
            name="Слабость",
            description="Снижает стоимость карты противника",
            effect=CardEffectConfig.model_validate(
                {"type": "reduce_enemy_value", "chance": 1.0, "percent": 0.5}
            ),
        )
        session.add(ability)
        await session.flush()

        card1 = await session.scalar(select(Card).where(Card.id == 1))
        card1.ability_id = 1
        await session.flush()

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    # Умение игрока 1 снижает стоимость карты игрока 2: 900 → 450.
    # Итог: 1000 против 450 — победа игрока 1.
    assert result.match.winner_id == 1

    async with sessionmaker() as session:
        card1 = await session.scalar(select(Card).where(Card.id == 1))
        card2 = await session.scalar(select(Card).where(Card.id == 2))
        assert card1.value == 1000
        assert card2.value == 900

        usercard1 = await session.scalar(select(UserCard).where(UserCard.id == 1))
        assert usercard1.quantity == 1
        assert usercard1.shiny is False


async def test_deck_buff_ability_applies_in_match(sessionmaker, base_data) -> None:
    """Умение «все карты колоды +5%» работает через полный цикл матча."""
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=1000)
        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=900)

        ability = CardAbility(
            id=1,
            name="Воодушевление",
            description=(
                "С вероятностью 10% стоимость всех карт в колоде игрока "
                "повышается на 5%."
            ),
            effect=CardEffectConfig.model_validate(
                {
                    "type": "increase_own_deck_value",
                    # chance=1.0 для детерминированности теста.
                    "chance": 1.0,
                    "percent": 0.05,
                }
            ),
        )
        session.add(ability)
        await session.flush()

        card1 = await session.scalar(select(Card).where(Card.id == 1))
        card1.ability_id = 1
        await session.flush()

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    # Буст колоды игрока 1: 1000 → 1050 против 900 — победа игрока 1.
    assert result.match.winner_id == 1

    # Стоимость карт в коллекции не изменилась.
    async with sessionmaker() as session:
        card1 = await session.scalar(select(Card).where(Card.id == 1))
        card2 = await session.scalar(select(Card).where(Card.id == 2))
        assert card1.value == 1000
        assert card2.value == 900


async def test_match_rounds_store_effects_history(sessionmaker, base_data) -> None:
    """Раунды матча сохраняют снимки карт и журнал эффектов."""
    from animecards.database.models import PvpMatchRound

    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=1000)
        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=900)

        ability = CardAbility(
            id=1,
            name="Щит",
            effect=CardEffectConfig.model_validate(
                {"type": "reduce_enemy_value", "chance": 1.0, "percent": 0.1}
            ),
        )
        session.add(ability)
        await session.flush()

        card1 = await session.scalar(select(Card).where(Card.id == 1))
        card1.ability_id = 1
        await session.flush()

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)
    assert result.match is not None

    async with sessionmaker() as session:
        rounds = list(
            (
                await session.scalars(
                    select(PvpMatchRound).where(
                        PvpMatchRound.match_id == result.match.match_id
                    )
                )
            ).all()
        )

    rarity1_round = next(r for r in rounds if r.rarity_id == 1)

    assert rarity1_round.player1_card is not None
    assert rarity1_round.player2_card is not None
    # Умение принадлежит карте игрока 1 (player2 матча): 1000 против 900.
    assert rarity1_round.player2_card.ability_name == "Щит"
    # Сработавшее умение зафиксировано в журнале раунда:
    # стоимость карты игрока 1 снижена 900 → 810.
    triggered = [e for e in rarity1_round.effects.effects if e.triggered]
    assert len(triggered) == 1
    assert triggered[0].owner_player == 2
    assert triggered[0].value_before == 900
    assert triggered[0].value_after == 810
    # 1000 (карта игрока 1) против 810 — раунд выигрывает player2.
    assert rarity1_round.winner_player == 2


async def _setup_shiny_gate_test(
    sessionmaker,
    *,
    has_shiny_version: bool,
    usercard_shiny: bool,
) -> None:
    """Карта 1 (игрок 1, умение -50%) и карта 2 (игрок 2, без умения).

    Стоимость карты 1 — 100 ¥ (shiny-цена 150 ¥), карты 2 — 90 ¥.
    """
    async with sessionmaker.begin() as session:
        await create_card(session, card_id=1, user_id=1, rarity_id=1, value=100)
        card1 = await session.scalar(select(Card).where(Card.id == 1))
        if has_shiny_version:
            card1.shiny_icon = "shiny.webp"

        ability = CardAbility(
            id=1,
            name="Слабость",
            effect=CardEffectConfig.model_validate(
                {"type": "reduce_enemy_value", "chance": 1.0, "percent": 0.5}
            ),
        )
        session.add(ability)
        await session.flush()
        card1.ability_id = 1

        usercard1 = await session.scalar(
            select(UserCard).where(UserCard.user_id == 1, UserCard.card_id == 1)
        )
        usercard1.shiny = usercard_shiny

        await create_card(session, card_id=2, user_id=2, rarity_id=1, value=90)

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, 1)
    await deck_service.set_card(2, 2)


async def test_ability_inactive_on_non_shiny_instance(sessionmaker, base_data) -> None:
    """Умение карты с shiny-версией не работает на не-shiny экземпляре."""
    await _setup_shiny_gate_test(
        sessionmaker, has_shiny_version=True, usercard_shiny=False
    )

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    # Умение не проверняется: победа базовой стоимостью 100 против 90.
    assert result.match.winner_id == 1

    round1 = next(r for r in result.match.rounds if r.rarity_id == 1)
    assert round1.effects.effects == []
    assert round1.player2_card.final_value == 100


async def test_ability_active_on_shiny_instance(sessionmaker, base_data) -> None:
    """Умение карты с shiny-версией работает на shiny-экземпляре."""
    await _setup_shiny_gate_test(
        sessionmaker, has_shiny_version=True, usercard_shiny=True
    )

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    assert result.match.winner_id == 1

    round1 = next(r for r in result.match.rounds if r.rarity_id == 1)
    triggered = [e for e in round1.effects.effects if e.triggered]
    assert len(triggered) == 1
    # Shiny-цена карты игрока 1 — 150 ¥; умение снижает 90 → 45.
    assert triggered[0].value_before == 90
    assert triggered[0].value_after == 45
    assert round1.player1_card.final_value == 45
    assert round1.player2_card.final_value == 150


async def test_ability_active_without_shiny_version(sessionmaker, base_data) -> None:
    """Умение карты без shiny-версии работает всегда, даже не-shiny."""
    await _setup_shiny_gate_test(
        sessionmaker, has_shiny_version=False, usercard_shiny=False
    )

    matchmaking = PvPMatchmakingService(sessionmaker)
    await matchmaking.enqueue(1)
    result = await matchmaking.enqueue(2)

    assert result.match is not None
    assert result.match.winner_id == 1

    round1 = next(r for r in result.match.rounds if r.rarity_id == 1)
    triggered = [e for e in round1.effects.effects if e.triggered]
    assert len(triggered) == 1
    assert triggered[0].value_before == 90
    assert triggered[0].value_after == 45


async def test_process_queue_matches_multiple_pairs_per_pass(
    sessionmaker, base_data
) -> None:
    """Один проход process_queue подбирает несколько непересекающихся пар."""
    async with sessionmaker.begin() as session:
        session.add(User(id=4, name="Dave"))
        uc1 = await create_card(session, card_id=1, user_id=1, rarity_id=1, value=500)
        uc2 = await create_card(session, card_id=2, user_id=2, rarity_id=1, value=650)
        uc3 = await create_card(session, card_id=3, user_id=3, rarity_id=1, value=900)
        uc4 = await create_card(session, card_id=4, user_id=4, rarity_id=1, value=1050)

    deck_service = PvPDeckService(sessionmaker)
    await deck_service.set_card(1, uc1.id)
    await deck_service.set_card(2, uc2.id)
    await deck_service.set_card(3, uc3.id)
    await deck_service.set_card(4, uc4.id)

    matchmaking = PvPMatchmakingService(sessionmaker)
    for user_id in (1, 2, 3, 4):
        # Разница в целевых парах (150) больше начального допуска (100):
        # при постановке в очередь матчи не создаются.
        result = await matchmaking.enqueue(user_id)
        assert result.match is None

    # Стареем очереди: допуск растёт до 200. Пары (1, 2) и (3, 4) подходят,
    # пересечение невозможно — разница между кластерами ≥ 250.
    async with sessionmaker.begin() as session:
        queue_repo = PvPMatchQueueRepository(session)
        rows = await queue_repo.get_waiting(base_data["season_id"])
        assert len(rows) == 4
        past = datetime.now(UTC) - timedelta(seconds=61)
        for row in rows:
            row.created_at = past
        await session.flush()

    finished = await matchmaking.process_queue()

    assert len(finished) == 2
    pairs = {frozenset((match.player1_id, match.player2_id)) for match in finished}
    assert pairs == {frozenset((1, 2)), frozenset((3, 4))}

    async with sessionmaker() as session:
        matches = list((await session.scalars(select(PvpMatch))).all())
        assert len(matches) == 2

        queue_repo = PvPMatchQueueRepository(session)
        for user_id in (1, 2, 3, 4):
            assert await queue_repo.get_by_player(user_id) is None
