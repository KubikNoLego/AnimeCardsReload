"""Тесты реферальной системы: регистрация, подсчёт карт и начисление наград."""

import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from animecards.backend.bot.handlers import start as start_handlers
from animecards.backend.services.gachaservice import (
    CardResult,
    CardsResult,
    GachaService,
)
from animecards.backend.services.pvpservice import PvPSeasonService
from animecards.backend.services.pvpservice.config import (
    PvPConfig,
    SeasonRewardsConfig,
)
from animecards.backend.services.referralservice import (
    ReferralRegistration,
    ReferralReward,
    ReferralService,
)
from animecards.backend.services.userservice import UserService
from animecards.backend.settings import Settings
from animecards.database.models import (
    Card,
    Profile,
    Referral,
    User,
    UserCard,
    Verse,
)
from animecards.database.models.types import CardType
from animecards.database.repositories.referral_repository import ReferralRepository
from animecards.database.repositories.season_repository import UserSeasonRepository
from animecards.database.repositories.user_cards_repository import (
    UserCardsRepository,
)
from animecards.schemas.pvp import (
    CardReward,
    ConsolationReward,
    RewardTier,
    YenReward,
)

SEASON = 1


@pytest.fixture
async def referral_service(sessionmaker) -> ReferralService:
    return ReferralService(sessionmaker, UserService(sessionmaker))


async def _add_unique_cards(
    sessionmaker, user_id: int, count: int, start_id: int = 100
) -> None:
    """Добавляет ``count`` разных карт в инвентарь пользователя."""
    async with sessionmaker.begin() as session:
        for offset in range(count):
            card_id = start_id + offset
            session.add(
                Card(
                    id=card_id,
                    name=f"card-{card_id}",
                    value=10,
                    verse_id=1,
                    rarity_id=1 + offset % 5,
                    icon="icon.webp",
                    shiny_icon=None,
                    droppable=True,
                )
            )
            session.add(
                UserCard(user_id=user_id, card_id=card_id, quantity=1, shiny=False)
            )


async def _balances(sessionmaker, *user_ids: int) -> dict[int, int]:
    async with sessionmaker() as session:
        users = list(
            (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()
        )
        return {user.id: user.balance for user in users}


async def _referral_row(sessionmaker, invitee_id: int) -> Referral | None:
    async with sessionmaker() as session:
        return await session.scalar(
            select(Referral).where(Referral.referral_id == invitee_id)
        )


# ---------------------------------------------------------------------------
# Регистрация приглашённых
# ---------------------------------------------------------------------------


async def test_register_referral_creates_link(
    sessionmaker, base_data, referral_service
):
    """Корректный реферальный параметр создаёт связь с наградой из конфига."""
    registration = await referral_service.register_referral(
        referral_id=2, referrer_id=1
    )

    link = registration.link
    assert link is not None
    assert link.user_id == 1  # пригласивший
    assert link.referral_id == 2  # приглашённый
    assert link.reward == Settings.referral.reward_amount
    assert link.claimed is False
    assert registration.reward is None  # карт нет — награда не начислена


async def test_plain_registration_without_referral_still_works(
    sessionmaker, base_data, referral_service
):
    """Обынная регистрация без реферального параметра работает как прежде."""
    user_service = UserService(sessionmaker)
    await user_service.create_or_update(user_id=4, username=None, name="Dave")

    assert await user_service.get_user(4) is not None
    assert await _referral_row(sessionmaker, 4) is None


async def test_self_referral_rejected(sessionmaker, base_data, referral_service):
    """Пользователь не может пригласить самого себя."""
    registration = await referral_service.register_referral(
        referral_id=1, referrer_id=1
    )

    assert registration.link is None
    assert registration.reward is None
    assert await _referral_row(sessionmaker, 1) is None


async def test_referral_with_nonexistent_referrer_rejected(
    sessionmaker, base_data, referral_service
):
    """Несуществующий пригласивший не ломает регистрацию и связь не создаётся."""
    registration = await referral_service.register_referral(
        referral_id=2, referrer_id=999
    )

    assert registration.link is None
    assert registration.reward is None
    assert await _referral_row(sessionmaker, 2) is None


async def test_repeated_start_does_not_duplicate_and_keeps_referrer(
    sessionmaker, base_data, referral_service
):
    """Повторный /start не создаёт дублей и не меняет пригласившего."""
    first = await referral_service.register_referral(referral_id=2, referrer_id=1)
    second = await referral_service.register_referral(referral_id=2, referrer_id=3)

    assert first.link is not None and second.link is not None
    assert second.link.id == first.link.id
    assert second.link.user_id == 1  # пригласивший не сменился
    assert second.reward is None

    async with sessionmaker() as session:
        links = list((await session.scalars(select(Referral))).all())
    assert len(links) == 1


async def test_one_referrer_can_have_many_invitees(
    sessionmaker, base_data, referral_service
):
    """У одного пригласившего может быть несколько разных приглашённых."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await referral_service.register_referral(referral_id=3, referrer_id=1)

    async with sessionmaker() as session:
        links = list(
            (await session.scalars(select(Referral).where(Referral.user_id == 1))).all()
        )
    assert len(links) == 2


async def test_concurrent_registration_does_not_duplicate(
    sessionmaker, base_data, referral_service
):
    """Параллельная регистрация одного приглашённого не создаёт дублей."""

    async def _register() -> ReferralRegistration:
        return await referral_service.register_referral(referral_id=2, referrer_id=1)

    results = await asyncio.gather(_register(), _register())

    assert all(result.link is not None for result in results)
    async with sessionmaker() as session:
        links = list((await session.scalars(select(Referral))).all())
    assert len(links) == 1


# ---------------------------------------------------------------------------
# Мгновенное начисление при регистрации уже собранной коллекции
# ---------------------------------------------------------------------------


async def test_registration_grants_reward_when_invitee_already_has_required_cards(
    sessionmaker, base_data, referral_service
):
    """Приглашённый уже собрал 20 уникальных карт — награда начисляется сразу."""
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    registration = await referral_service.register_referral(
        referral_id=2, referrer_id=1
    )

    reward = registration.reward
    assert reward is not None
    assert reward.referrer_id == 1
    assert reward.invitee_id == 2
    assert reward.amount == Settings.referral.reward_amount
    assert reward.cards_required == Settings.referral.cards_required

    link = registration.link
    assert link is not None
    assert link.claimed is True

    balances = await _balances(sessionmaker, 1, 2)
    assert balances[1] == Settings.referral.reward_amount
    assert balances[2] == 0  # приглашённому ничего не начисляется


async def test_registration_without_reward_when_invitee_has_19_cards(
    sessionmaker, base_data, referral_service
):
    """19 уникальных карт при регистрации — награда не начисляется."""
    await _add_unique_cards(sessionmaker, user_id=2, count=19)

    registration = await referral_service.register_referral(
        referral_id=2, referrer_id=1
    )

    assert registration.reward is None
    link = await _referral_row(sessionmaker, 2)
    assert link is not None
    assert link.claimed is False
    assert (await _balances(sessionmaker, 1))[1] == 0


async def test_registration_ignores_card_copies_when_counting(
    sessionmaker, base_data, referral_service
):
    """Копии не помогают достичь порога: считаются только уникальные card_id."""
    # 15 уникальных карт, 5 из них по 2 экземпляра — всего 20, уникальных 15.
    async with sessionmaker.begin() as session:
        for offset in range(15):
            card_id = 300 + offset
            session.add(
                Card(
                    id=card_id,
                    name=f"card-{card_id}",
                    value=10,
                    verse_id=1,
                    rarity_id=1 + offset % 5,
                    icon="icon.webp",
                    shiny_icon=None,
                    droppable=True,
                )
            )
            quantity = 2 if offset < 5 else 1
            session.add(
                UserCard(user_id=2, card_id=card_id, quantity=quantity, shiny=False)
            )

    registration = await referral_service.register_referral(
        referral_id=2, referrer_id=1
    )

    assert registration.reward is None  # уникальных карт 15 < 20
    link = await _referral_row(sessionmaker, 2)
    assert link is not None
    assert link.claimed is False
    assert (await _balances(sessionmaker, 1))[1] == 0


async def test_repeated_start_after_grant_does_not_regift(
    sessionmaker, base_data, referral_service
):
    """Повторный /start после начисления не выдаёт награду повторно."""
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    first = await referral_service.register_referral(referral_id=2, referrer_id=1)
    assert first.reward is not None

    second = await referral_service.register_referral(referral_id=2, referrer_id=3)
    assert second.reward is None  # награда уже получена
    assert second.link is not None
    assert second.link.id == first.link.id

    async with sessionmaker() as session:
        links = list((await session.scalars(select(Referral))).all())
    assert len(links) == 1

    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


async def test_concurrent_registration_and_progress_check(
    sessionmaker, base_data, referral_service
):
    """Параллельные регистрация и проверка прогресса дают ровно одну награду."""
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async def _register() -> ReferralRegistration:
        return await referral_service.register_referral(referral_id=2, referrer_id=1)

    async def _check() -> ReferralReward | None:
        async with sessionmaker.begin() as session:
            return await referral_service.check_referral_progress(session, 2)

    results = await asyncio.gather(_register(), _register(), _check())

    granted = []
    for result in results:
        if isinstance(result, ReferralRegistration):
            if result.reward is not None:
                granted.append(result.reward)
        elif isinstance(result, ReferralReward):
            granted.append(result)

    # Атомарное условие claim_reward допускает ровно одну выплату на гонку.
    assert len(granted) == 1

    async with sessionmaker() as session:
        links = list((await session.scalars(select(Referral))).all())
    assert len(links) == 1
    assert links[0].claimed is True

    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


async def test_registration_transaction_error_leaves_no_partial_state(
    sessionmaker, base_data, referral_service, monkeypatch
):
    """Ошибка транзакции при регистрации не оставляет частичного начисления."""
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    original_check = ReferralService.check_referral_progress

    async def failing_check(self, session, user_id):
        reward = await original_check(self, session, user_id)
        assert reward is not None  # начисление внутри транзакции состоялось
        raise RuntimeError("сбой транзакции после начисления")

    monkeypatch.setattr(ReferralService, "check_referral_progress", failing_check)

    with pytest.raises(RuntimeError):
        await referral_service.register_referral(referral_id=2, referrer_id=1)

    # Транзакция откатана: связи нет, баланс не изменён.
    assert await _referral_row(sessionmaker, 2) is None
    assert (await _balances(sessionmaker, 1))[1] == 0

    # После ошибки регистрацию можно повторить — она пройдёт штатно.
    monkeypatch.undo()
    registration = await referral_service.register_referral(
        referral_id=2, referrer_id=1
    )
    assert registration.reward is not None
    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


# ---------------------------------------------------------------------------
# Подсчёт уникальных карт
# ---------------------------------------------------------------------------


async def test_count_unique_cards_ignores_copies(sessionmaker):
    """Копии одной карты не увеличивают число уникальных."""
    async with sessionmaker.begin() as session:
        # 1 карта A, 5 копий карты B, 3 копии карты C.
        session.add_all(
            [
                UserCard(user_id=1, card_id=1, quantity=1, shiny=False),
                UserCard(user_id=1, card_id=2, quantity=5, shiny=False),
                UserCard(user_id=1, card_id=3, quantity=3, shiny=False),
            ]
        )

    async with sessionmaker() as session:
        unique = await UserCardsRepository(session).count_unique_cards(1)

    assert unique == 3


async def test_threshold_not_reached_with_19_cards(
    sessionmaker, base_data, referral_service
):
    """19 разных карт — порог не достигнут, награда не начисляется."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=19)

    async with sessionmaker.begin() as session:
        reward = await referral_service.check_referral_progress(session, 2)

    assert reward is None
    assert (await _balances(sessionmaker, 1))[1] == 0


async def test_existing_collection_of_20_cards_counts(
    sessionmaker, base_data, referral_service
):
    """Уже собранная коллекция из 20 карт учитывается при проверке."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    # Приглашённый получает дубликат уже известной карты.
    async with sessionmaker.begin() as session:
        entry = await session.scalar(
            select(UserCard).where(UserCard.user_id == 2, UserCard.card_id == 100)
        )
        assert entry is not None
        entry.quantity += 1

        reward = await referral_service.check_referral_progress(session, 2)

    assert reward is not None
    assert reward.referrer_id == 1
    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


async def test_check_without_referral_link_is_safe(
    sessionmaker, base_data, referral_service
):
    """Проверка пользователя без реферальной связи не падает и не начисляет."""
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async with sessionmaker.begin() as session:
        reward = await referral_service.check_referral_progress(session, 2)

    assert reward is None
    assert (await _balances(sessionmaker, 1))[1] == 0


# ---------------------------------------------------------------------------
# Начисление награды
# ---------------------------------------------------------------------------


async def test_reward_granted_to_referrer_not_invitee(
    sessionmaker, base_data, referral_service
):
    """При достижении порога награду получает именно пригласивший."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async with sessionmaker.begin() as session:
        reward = await referral_service.check_referral_progress(session, 2)

    assert reward is not None
    assert reward.referrer_id == 1
    assert reward.invitee_id == 2
    assert reward.amount == Settings.referral.reward_amount
    assert reward.cards_required == Settings.referral.cards_required

    balances = await _balances(sessionmaker, 1, 2)
    assert balances[1] == Settings.referral.reward_amount
    assert balances[2] == 0

    link = await _referral_row(sessionmaker, 2)
    assert link is not None and link.claimed is True


async def test_reward_amount_from_config(
    sessionmaker, base_data, referral_service, monkeypatch
):
    """Сумма награды берётся из конфигурации."""
    monkeypatch.setattr(Settings.referral, "reward_amount", 500)

    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async with sessionmaker.begin() as session:
        reward = await referral_service.check_referral_progress(session, 2)

    assert reward is not None
    assert reward.amount == 500
    assert (await _balances(sessionmaker, 1))[1] == 500


async def test_legacy_zero_reward_falls_back_to_config(
    sessionmaker, base_data, referral_service
):
    """Старая связь с reward=0 получает награду по текущему конфигу."""
    async with sessionmaker.begin() as session:
        await ReferralRepository(session).create_referral(1, referral_id=2, reward=0)

    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async with sessionmaker.begin() as session:
        reward = await referral_service.check_referral_progress(session, 2)

    assert reward is not None
    assert reward.amount == Settings.referral.reward_amount
    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount

    link = await _referral_row(sessionmaker, 2)
    assert link is not None
    assert link.reward == Settings.referral.reward_amount


async def test_repeat_check_does_not_grant_again(
    sessionmaker, base_data, referral_service
):
    """Повторная проверка не выдаёт награду повторно."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async with sessionmaker.begin() as session:
        first = await referral_service.check_referral_progress(session, 2)
    assert first is not None

    # Приглашённый продолжает собирать карты — повторных выплат нет.
    async with sessionmaker.begin() as session:
        entry = await session.scalar(
            select(UserCard).where(UserCard.user_id == 2, UserCard.card_id == 100)
        )
        entry.quantity += 1
        second = await referral_service.check_referral_progress(session, 2)

    assert second is None
    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


async def test_parallel_checks_do_not_double_grant(
    sessionmaker, base_data, referral_service
):
    """Параллельная обработка нескольких событий не создаёт двойную выплату."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    async def _check() -> object:
        async with sessionmaker.begin() as session:
            return await referral_service.check_referral_progress(session, 2)

    results = await asyncio.gather(_check(), _check())
    granted = [result for result in results if result is not None]

    assert len(granted) == 1
    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


async def test_transaction_rollback_leaves_no_partial_state(
    sessionmaker, base_data, referral_service
):
    """Откат транзакции не оставляет частично выполненную операцию."""
    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    with pytest.raises(RuntimeError):
        async with sessionmaker.begin() as session:
            reward = await referral_service.check_referral_progress(session, 2)
            assert reward is not None
            raise RuntimeError("сбой после начисления")

    assert (await _balances(sessionmaker, 1))[1] == 0
    link = await _referral_row(sessionmaker, 2)
    assert link is not None and link.claimed is False

    # После отката награда может быть выдана снова.
    async with sessionmaker.begin() as session:
        reward = await referral_service.check_referral_progress(session, 2)
    assert reward is not None


# ---------------------------------------------------------------------------
# Интеграция с реальными потоками получения карт
# ---------------------------------------------------------------------------


async def test_gacha_open_banner_grants_referral_reward(
    sessionmaker, base_data, referral_service, monkeypatch
):
    """Открытие стандартного баннера автоматически выдаёт награду пригласившему."""
    # Пул стандартного баннера: ежедневная вселенная со стандартной картой.
    async with sessionmaker.begin() as session:
        session.add(Verse(id=2, name="DailyVerse", daily=True))
        session.add(Profile(id=2, joined=datetime.now(UTC)))
        session.add(
            Card(
                id=300,
                name="card-300",
                value=100,
                card_type=CardType.STANDARD,
                verse_id=2,
                rarity_id=1,
                icon="icon.webp",
                shiny_icon=None,
                droppable=True,
            )
        )

    await referral_service.register_referral(referral_id=2, referrer_id=1)
    await _add_unique_cards(sessionmaker, user_id=2, count=19, start_id=200)

    gacha = GachaService(sessionmaker)

    dropped_card = Card(
        id=300,
        name="card-300",
        value=100,
        card_type=CardType.STANDARD,
        verse_id=2,
        rarity_id=1,
        icon="icon.webp",
        shiny_icon=None,
        droppable=True,
    )
    dropped = CardsResult(cards=(CardResult(card=dropped_card, shiny=False),))
    monkeypatch.setattr(gacha.draw_service, "draw", lambda **kwargs: dropped)

    result = await gacha.open_banner(banner_id=1, user_id=2, amount=1)

    assert result.referral_reward is not None
    assert result.referral_reward.referrer_id == 1
    assert result.referral_reward.invitee_id == 2
    assert result.referral_reward.amount == Settings.referral.reward_amount

    balances = await _balances(sessionmaker, 1, 2)
    assert balances[1] == Settings.referral.reward_amount

    link = await _referral_row(sessionmaker, 2)
    assert link is not None and link.claimed is True


async def test_season_finalize_notifies_referral_reward(
    sessionmaker, base_data, referral_service, monkeypatch
):
    """Сезонная награда картой доводит приглашённого до порога; колбэк получает награду."""
    from conftest import create_card

    async with sessionmaker.begin() as session:
        await create_card(
            session, card_id=100, user_id=3, rarity_id=1, value=1, name="limit-card"
        )

    await _add_unique_cards(sessionmaker, user_id=2, count=19, start_id=200)
    await referral_service.register_referral(referral_id=2, referrer_id=1)

    async with sessionmaker.begin() as session:
        await UserSeasonRepository(session).add_stats(
            user_id=2, season_id=SEASON, wins=30
        )

    config = PvPConfig(
        rewards=SeasonRewardsConfig(
            tiers=(
                RewardTier(
                    first_place=1,
                    last_place=1,
                    rewards=[
                        YenReward(amount=100),
                        CardReward(card_id=100, yen_equivalent=500),
                    ],
                ),
            ),
            consolation=ConsolationReward(min_wins=10, rewards=[]),
        )
    )
    monkeypatch.setattr(
        "animecards.backend.services.pvpservice.season.PVP_CONFIG", config
    )

    service = PvPSeasonService(sessionmaker)
    collected = []
    assert (
        await service.finalize_season(SEASON, on_referral_reward=collected.append)
        is True
    )

    assert len(collected) == 1
    reward = collected[0]
    assert reward.referrer_id == 1
    assert reward.invitee_id == 2
    assert reward.amount == Settings.referral.reward_amount

    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount

    # Повторное завершение сезона ничего не выдаёт повторно.
    assert await service.finalize_season(SEASON) is False
    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount


# ---------------------------------------------------------------------------
# Уведомление при регистрации (обработчик /start)
# ---------------------------------------------------------------------------


class _CommitAwareBot:
    """Фиктивный бот, читающий баланс пригласившего в момент отправки.

    Новый session видит только закоммиченные данные, поэтому факт чтения
    баланса в момент отправки подтверждает, что уведомление отправляется
    уже после успешного коммита транзакции начисления.
    """

    def __init__(self, sessionmaker) -> None:
        self._sessionmaker = sessionmaker
        self.sent: list[tuple[int, str, str | None]] = []
        self.balances_at_send: list[int] = []

    async def send_message(
        self, chat_id: int, text: str, parse_mode: str | None = None
    ) -> None:
        async with self._sessionmaker() as session:
            balance = await session.scalar(
                select(User.balance).where(User.id == chat_id)
            )
        self.balances_at_send.append(balance)
        self.sent.append((chat_id, text, parse_mode))


class _FakeFromUser:
    def __init__(self, id: int, username: str | None, first_name: str) -> None:
        self.id = id
        self.username = username
        self.first_name = first_name


class _FakeStartMessage:
    def __init__(self, text: str, from_user: _FakeFromUser, bot) -> None:
        self.text = text
        self.from_user = from_user
        self.bot = bot
        self.answered: str | None = None

    async def answer(self, text: str, **kwargs) -> None:
        self.answered = text


async def test_notification_sent_after_successful_commit(sessionmaker, base_data):
    """Уведомление пригласившему отправляется после успешного коммита."""
    await _add_unique_cards(sessionmaker, user_id=2, count=20)

    bot = _CommitAwareBot(sessionmaker)
    message = _FakeStartMessage(
        text="/start ref_1",
        from_user=_FakeFromUser(id=2, username="invitee", first_name="Invited"),
        bot=bot,
    )

    user_service = UserService(sessionmaker)
    service = ReferralService(sessionmaker, user_service)
    start_handler = start_handlers._

    await start_handler(message, user_service, service)

    # Уведомление ушло пригласившему после коммита начисления.
    assert len(bot.sent) == 1
    chat_id, text, parse_mode = bot.sent[0]
    assert chat_id == 1
    assert parse_mode == "HTML"
    assert str(Settings.referral.reward_amount) in text
    assert str(Settings.referral.cards_required) in text
    # На момент отправки уведомления баланс уже закоммичен.
    assert bot.balances_at_send == [Settings.referral.reward_amount]

    assert (await _balances(sessionmaker, 1))[1] == Settings.referral.reward_amount
    link = await _referral_row(sessionmaker, 2)
    assert link is not None
    assert link.claimed is True
    assert message.answered is not None  # приветствие отправлено


async def test_start_without_referral_param_sends_no_notification(
    sessionmaker, base_data
):
    """/start без реферального параметра не создаёт связь и не уведомляет."""
    bot = _CommitAwareBot(sessionmaker)
    message = _FakeStartMessage(
        text="/start",
        from_user=_FakeFromUser(id=4, username="plain", first_name="Plain"),
        bot=bot,
    )

    user_service = UserService(sessionmaker)
    service = ReferralService(sessionmaker, user_service)
    start_handler = start_handlers._

    await start_handler(message, user_service, service)

    assert bot.sent == []
    assert message.answered is not None
    assert await user_service.get_user(4) is not None
    assert await _referral_row(sessionmaker, 4) is None
