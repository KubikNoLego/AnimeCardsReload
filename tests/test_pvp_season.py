"""Тесты сезонного рейтинга, мест и наград за завершение сезона."""

from datetime import date, timedelta

from sqlalchemy import select

from animecards.backend.services.pvpservice import PvPSeasonService
from animecards.backend.services.pvpservice.config import (
    PvPConfig,
    SeasonRewardsConfig,
)
from animecards.backend.services.pvpservice.season import (
    _position_value,
    compute_places,
    group_by_wins,
)
from animecards.database.models import (
    Season,
    SeasonResult,
    User,
    UserCard,
    UserSeason,
)
from animecards.database.repositories.season_repository import (
    UserSeasonRepository,
)
from animecards.database.repositories.season_result_repository import (
    SeasonResultRepository,
)
from animecards.schemas.pvp import (
    CardReward,
    ConsolationReward,
    RewardTier,
    YenReward,
)

SEASON = 1


def make_stats(user_id: int, wins: int, **extra) -> UserSeason:
    return UserSeason(
        user_id=user_id,
        season_id=SEASON,
        wins=wins,
        **extra,
    )


async def add_wins(sessionmaker, wins_by_user: dict[int, int]) -> None:
    async with sessionmaker.begin() as session:
        repo = UserSeasonRepository(session)
        for user_id, wins in wins_by_user.items():
            await repo.add_stats(user_id=user_id, season_id=SEASON, wins=wins)


async def balances(sessionmaker, user_ids: list[int]) -> dict[int, int]:
    from sqlalchemy import select

    async with sessionmaker() as session:
        users = list(
            (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()
        )
        return {user.id: user.balance for user in users}


async def results_by_user(
    sessionmaker, season_id: int = SEASON
) -> dict[int, SeasonResult]:
    async with sessionmaker() as session:
        results = await SeasonResultRepository(session).get_by_season(season_id)
        return {result.user_id: result for result in results}


# ---------------------------------------------------------------------------
# Места (сортировка «1224», только по победам)
# ---------------------------------------------------------------------------


def test_ties_share_place_and_skip_next() -> None:
    entries = [make_stats(1, 30), make_stats(2, 30), make_stats(3, 20)]

    placed = compute_places(entries)

    assert [place for _, place in placed] == [1, 1, 3]


def test_triple_tie_skips_to_fourth() -> None:
    entries = [
        make_stats(1, 10),
        make_stats(2, 10),
        make_stats(3, 10),
        make_stats(4, 5),
    ]

    placed = compute_places(entries)

    assert [place for _, place in placed] == [1, 1, 1, 4]


def test_no_tiebreakers_used() -> None:
    """Дополнительные показатели не разрешают равенство мест."""
    entries = [
        make_stats(1, 20, balance=100, contribution=50),
        make_stats(2, 20, balance=0, contribution=0),
    ]

    placed = compute_places(entries)

    assert placed[0][1] == placed[1][1] == 1


def test_group_by_wins() -> None:
    entries = [make_stats(1, 30), make_stats(2, 30), make_stats(3, 20)]

    groups = group_by_wins(entries)

    assert len(groups) == 2
    assert groups[0].place == 1
    assert len(groups[0].entries) == 2
    assert groups[1].place == 3
    assert len(groups[1].entries) == 1


# ---------------------------------------------------------------------------
# Статистика побед
# ---------------------------------------------------------------------------


async def test_losses_and_draws_do_not_reduce_wins(sessionmaker, base_data) -> None:
    """Поражения и ничьи не уменьшают количество побед."""
    await add_wins(sessionmaker, {1: 5})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    async with sessionmaker() as session:
        stats = await session.scalar(select(UserSeason).where(UserSeason.user_id == 1))
        assert stats.wins == 5

    results = await results_by_user(sessionmaker)
    assert results[1].wins == 5


# ---------------------------------------------------------------------------
# Раздел наград при равенстве мест
# ---------------------------------------------------------------------------


async def test_reward_split_between_tied_firsts(sessionmaker, base_data) -> None:
    """Два игрока делят 1-е место: (награда_1 + награда_2) / 2."""
    await add_wins(sessionmaker, {1: 30, 2: 30})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    # По умолчанию: 1 место — 10 000 ¥, 2–3 места — 5 000 ¥.
    # Фонд = 10 000 + 5 000 = 15 000; каждому по 7 500 ¥.
    results = await results_by_user(sessionmaker)
    assert results[1].place == 1
    assert results[2].place == 1
    assert results[1].reward.yen == 7500
    assert results[2].reward.yen == 7500

    balances_map = await balances(sessionmaker, [1, 2])
    assert balances_map[1] == 7500
    assert balances_map[2] == 7500


async def test_group_crossing_tier_boundary(sessionmaker, base_data) -> None:
    """Группа занимает позиции 10 и 11 — фонд складывается из двух категорий."""
    above = {user_id: 100 - index for index, user_id in enumerate(range(10, 19))}
    await add_wins(sessionmaker, {**above, 20: 91, 21: 91})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    results = await results_by_user(sessionmaker)
    # Игроки делят место 10; фонд = наград за позиции 10 и 11:
    # категория 4–10 (2 500 ¥) + категория 11–50 (1 000 ¥) = 3 500 ¥;
    # каждому по 1 750 ¥.
    assert results[20].place == 10
    assert results[21].place == 10
    assert results[20].reward.yen == 1750
    assert results[21].reward.yen == 1750


async def test_remainder_distributed_predictably(sessionmaker, base_data) -> None:
    """Остаток при делении фонда распределяется предсказуемо."""
    await add_wins(sessionmaker, {1: 10, 2: 10, 3: 10})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    # Фонд = 10 000 + 5 000 + 5 000 = 20 000; 20 000 / 3 = 6 666 остаток 2.
    # Первые двое (по порядку места) получают по 6 667 ¥.
    results = await results_by_user(sessionmaker)
    assert results[1].reward.yen == 6667
    assert results[2].reward.yen == 6667
    assert results[3].reward.yen == 6666

    total = sum(result.reward.yen for result in results.values())
    assert total == 20000


# ---------------------------------------------------------------------------
# Эксклюзивные карты
# ---------------------------------------------------------------------------


async def test_exclusive_card_converted_to_yen(
    sessionmaker, base_data, monkeypatch
) -> None:
    """Лимитированная карта в общем фонде конвертируется в йены."""
    from conftest import create_card

    async with sessionmaker.begin() as session:
        # Карта принадлежит игроку 3 (не победителю) — как эксклюзив в мире.
        await create_card(session, card_id=100, user_id=3, rarity_id=1, value=1)

    config = PvPConfig(
        rewards=SeasonRewardsConfig(
            tiers=(
                RewardTier(
                    first_place=1,
                    last_place=1,
                    rewards=[
                        YenReward(amount=10000),
                        CardReward(card_id=100, yen_equivalent=20000),
                    ],
                ),
                RewardTier(
                    first_place=2,
                    last_place=3,
                    rewards=[YenReward(amount=5000)],
                ),
            ),
            consolation=ConsolationReward(min_wins=10, rewards=[]),
        )
    )
    monkeypatch.setattr(
        "animecards.backend.services.pvpservice.season.PVP_CONFIG", config
    )

    await add_wins(sessionmaker, {1: 30, 2: 30})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    # Пример из ТЗ: фонд = 10 000 + 20 000 + 5 000 = 35 000; по 17 500 ¥.
    results = await results_by_user(sessionmaker)
    assert results[1].reward.yen == 17500
    assert results[2].reward.yen == 17500
    assert results[1].reward.cards == []
    assert results[2].reward.cards == []

    # Карта НЕ выдаётся каждому целиком — только денежный эквивалент.
    async with sessionmaker() as session:
        cards = list(
            (
                await session.scalars(select(UserCard).where(UserCard.card_id == 100))
            ).all()
        )
        assert all(card.user_id not in (1, 2) for card in cards)


async def test_solo_winner_gets_actual_card_reward(
    sessionmaker, base_data, monkeypatch
) -> None:
    """Одиночное место получает награду в натуре, включая карту."""
    from conftest import create_card

    # Карта существует до завершения сезона: в сводке будет её имя.
    async with sessionmaker.begin() as session:
        await create_card(
            session,
            card_id=100,
            user_id=3,
            rarity_id=1,
            value=1,
            name="limit-card",
        )

    config = PvPConfig(
        rewards=SeasonRewardsConfig(
            tiers=(
                RewardTier(
                    first_place=1,
                    last_place=1,
                    rewards=[
                        YenReward(amount=1000),
                        CardReward(card_id=100, yen_equivalent=5000),
                    ],
                ),
            ),
            consolation=ConsolationReward(min_wins=10, rewards=[]),
        )
    )
    monkeypatch.setattr(
        "animecards.backend.services.pvpservice.season.PVP_CONFIG", config
    )

    await add_wins(sessionmaker, {1: 30})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    async with sessionmaker() as session:
        usercard = await session.scalar(
            select(UserCard).where(UserCard.user_id == 1, UserCard.card_id == 100)
        )
        assert usercard is not None
        assert usercard.quantity == 1

    results = await results_by_user(sessionmaker)
    assert results[1].reward.yen == 1000
    assert len(results[1].reward.cards) == 1
    assert results[1].reward.cards[0].card_name == "limit-card"

    balances_map = await balances(sessionmaker, [1])
    assert balances_map[1] == 1000


# ---------------------------------------------------------------------------
# Утешительная награда
# ---------------------------------------------------------------------------


def test_position_value_consolation_gating() -> None:
    """Утешительная награда только при минимум 10 победах."""
    config = SeasonRewardsConfig(
        tiers=(
            RewardTier(first_place=1, last_place=50, rewards=[YenReward(amount=1000)]),
        ),
        consolation=ConsolationReward(min_wins=10, rewards=[YenReward(amount=500)]),
    )

    # Позиции внутри наградного диапазона.
    assert _position_value(1, 100, config) == 1000
    assert _position_value(50, 100, config) == 1000

    # Ниже 50-го места: утешение только при >= 10 победах.
    assert _position_value(51, 12, config) == 500
    assert _position_value(51, 10, config) == 500
    assert _position_value(51, 9, config) == 0
    assert _position_value(100, 0, config) == 0


async def test_consolation_reward_integration(sessionmaker, base_data) -> None:
    """50 игроков делят 1-е место; ниже 50-го — утешение только при >= 10 победах."""
    tied = {user_id: 100 for user_id in range(10, 60)}
    await add_wins(sessionmaker, {**tied, 60: 12, 61: 5})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    results = await results_by_user(sessionmaker)

    # 50 игроков делят место 1; фонд складывается из наград за позиции 1–50:
    # 10 000 + 2×5 000 + 7×2 500 + 40×1 000 = 77 500 ¥; каждому по 1 550 ¥.
    for user_id in range(10, 60):
        assert results[user_id].place == 1
        assert results[user_id].reward.yen == 1550

    # Место 51 при 12 победах — утешительная награда 500 ¥.
    assert results[60].place == 51
    assert results[60].reward.yen == 500

    # Место 52 при 5 победах — без награды.
    assert results[61].place == 52
    assert results[61].reward.yen == 0
    assert results[61].reward.cards == []
    assert results[61].reward.items == []


# ---------------------------------------------------------------------------
# Идемпотентность и фиксация итогов
# ---------------------------------------------------------------------------


async def test_re_finalize_does_not_regrant(sessionmaker, base_data) -> None:
    """Повторное завершение сезона не выдаёт награды повторно."""
    await add_wins(sessionmaker, {1: 30})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    balances_before = await balances(sessionmaker, [1])
    results_before = await results_by_user(sessionmaker)

    # Повторный запуск — ничего не меняется.
    assert await service.finalize_season(SEASON) is False

    balances_after = await balances(sessionmaker, [1])
    results_after = await results_by_user(sessionmaker)

    assert balances_after == balances_before
    assert len(results_after) == len(results_before)
    assert results_after[1].reward.yen == results_before[1].reward.yen
    assert results_after[1].awarded is True
    assert results_after[1].awarded_at is not None


async def test_final_table_is_frozen(sessionmaker, base_data) -> None:
    """Итоговая таблица не зависит от последующих изменений статистики."""
    await add_wins(sessionmaker, {1: 30})

    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    # После завершения сезона статистика меняется — итоги остаются.
    await add_wins(sessionmaker, {1: 100})

    results = await results_by_user(sessionmaker)
    assert results[1].wins == 30
    assert results[1].place == 1


async def test_finalize_without_participants(sessionmaker, base_data) -> None:
    """Сезон без победителей завершается успешно и пуст."""
    service = PvPSeasonService(sessionmaker)
    assert await service.finalize_season(SEASON) is True

    results = await results_by_user(sessionmaker)
    assert results == {}


async def test_leaderboard_sorted_by_wins_only(sessionmaker, base_data) -> None:
    """Рейтинг сортируется исключительно по победам."""
    await add_wins(
        sessionmaker,
        {
            1: 5,  # много баланса, мало побед
            2: 30,
            3: 30,  # equal wins -> same place
        },
    )

    service = PvPSeasonService(sessionmaker)
    placed = await service.get_leaderboard(SEASON)

    assert [(entry.user_id, place) for entry, place in placed] == [
        (2, 1),
        (3, 1),
        (1, 3),
    ]

    user_place = await service.get_user_place(SEASON, 1)
    assert user_place == (3, 5)


# ---------------------------------------------------------------------------
# Завершение истёкших сезонов
# ---------------------------------------------------------------------------


async def test_finish_expired_seasons_is_idempotent(sessionmaker, base_data) -> None:
    """finish_expired_seasons завершает истёкший сезон и идемпотентен."""
    today = date.today()
    async with sessionmaker.begin() as session:
        session.add(
            Season(
                id=3,
                name="Прошлый сезон",
                banner_id=1,
                started_at=today - timedelta(days=10),
                ended_at=today - timedelta(days=5),
            )
        )
        repo = UserSeasonRepository(session)
        await repo.add_stats(user_id=1, season_id=3, wins=30)
        await repo.add_stats(user_id=2, season_id=3, wins=30)

    service = PvPSeasonService(sessionmaker)

    # Завершается только истёкший сезон 3: сезон 1 ещё идёт, сезон 2 в будущем.
    assert await service.finish_expired_seasons() == [3]

    # Повторный запуск идемпотентен: сезон уже обработан, повторной выдачи нет.
    assert await service.finish_expired_seasons() == []

    results = await results_by_user(sessionmaker, season_id=3)
    # Два игрока делят 1-е место: фонд 10 000 + 5 000 = 15 000 ¥, по 7 500 ¥.
    assert results[1].place == 1
    assert results[2].place == 1
    assert results[1].reward.yen == 7500
    assert results[2].reward.yen == 7500
    assert results[1].awarded is True

    balances_map = await balances(sessionmaker, [1, 2])
    assert balances_map[1] == 7500
    assert balances_map[2] == 7500
