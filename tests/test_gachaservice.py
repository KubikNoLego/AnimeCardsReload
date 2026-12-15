from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from animecards.backend.exceptions import (
    InsufficientFundsError,
    InvalidOpenAmountError,
    StandardBannerCooldownError,
    StandardBannerLimitError,
)
from animecards.backend.services.buffsservice import UserBuffs
from animecards.backend.services.gachaservice import (
    GACHA_CONFIG,
    CardResult,
    CardsResult,
    GachaConfig,
    GachaDrawService,
    GachaRewardService,
    GachaService,
)
from animecards.backend.settings import Settings
from animecards.database.models.banners import BannerPity
from animecards.database.models.cards import Card
from animecards.database.models.types import CardType


def make_card(
    card_id: int,
    rarity_id: int,
    *,
    shiny: bool = False,
    seasonal: bool = False,
    value: int = 100,
) -> Card:
    return Card(
        id=card_id,
        name=f"Card {card_id}",
        value=value,
        card_type=CardType.SEASONAL if seasonal else CardType.STANDARD,
        rarity_id=rarity_id,
        icon="card.png",
        shiny_icon="shiny.png" if shiny else None,
        droppable=True,
    )


def make_rarity(rarity_id: int, name: str, drop_rate: int = 100) -> SimpleNamespace:
    return SimpleNamespace(
        id=rarity_id,
        name=name,
        drop_rate=drop_rate,
        luck_multiplier=1.0,
    )


@pytest.fixture
def draw() -> GachaDrawService:
    return GachaDrawService(GACHA_CONFIG)


@pytest.fixture
def rarity_map() -> dict[int, SimpleNamespace]:
    return {
        3: make_rarity(3, "S"),
        4: make_rarity(4, "SR"),
        5: make_rarity(5, "SSR"),
    }


def test_natural_drop_resets_its_pity_counter(
    draw: GachaDrawService, rarity_map: dict[int, SimpleNamespace]
) -> None:
    pity = BannerPity(user_id=1, banner_id=1, ssr=2, sr=4, s=6)

    with patch.object(draw, "roll_rarity", return_value=rarity_map[4]):
        rarity = draw.select_rarity(rarity_map, pity, UserBuffs())

    assert rarity.id == 4
    assert (pity.ssr, pity.sr, pity.s) == (2, 0, 6)


def test_highest_guarantee_takes_priority_and_resets_its_counter(
    draw: GachaDrawService, rarity_map: dict[int, SimpleNamespace]
) -> None:
    pity = BannerPity(
        user_id=1,
        banner_id=1,
        ssr=GACHA_CONFIG.pity_ssr,
        sr=GACHA_CONFIG.pity_sr,
        s=GACHA_CONFIG.pity_s,
    )

    rarity = draw.select_rarity(rarity_map, pity, UserBuffs())

    assert rarity.id == GACHA_CONFIG.rarity_ssr
    assert (pity.ssr, pity.sr, pity.s) == (
        0,
        GACHA_CONFIG.pity_sr,
        GACHA_CONFIG.pity_s,
    )


def test_non_ssr_seasonal_card_is_never_selected_as_shiny(
    draw: GachaDrawService,
) -> None:
    card = make_card(10, 3, shiny=True, seasonal=True)
    rarity = make_rarity(3, "S")

    with patch.object(draw, "select_shiny", return_value=True) as shiny_roll:
        selected = draw.select_cards([card], [rarity], UserBuffs())

    assert list(selected) == [(card, False)]
    shiny_roll.assert_not_called()


def test_seasonal_ssr_is_duplicated_when_duplicator_is_enabled(
    draw: GachaDrawService,
) -> None:
    card = make_card(11, 5, shiny=True, seasonal=True)
    rarity = make_rarity(5, "SSR")

    selected = draw.select_cards([card], [rarity], UserBuffs(duplicator=True))

    assert list(selected) == [(card, False), (card, False)]


def test_roll_rejects_invalid_drop_weights(draw: GachaDrawService) -> None:
    pity = BannerPity(user_id=1, banner_id=1, ssr=0, sr=0, s=0)

    with pytest.raises(ValueError, match="Некорректные веса"):
        draw.roll_rarity({1: make_rarity(1, "C", drop_rate=0)}, pity, UserBuffs())


def test_zero_shiny_chance_never_selects_shiny() -> None:
    draw = GachaDrawService(GachaConfig(shiny_chance=0))

    assert draw.select_shiny(UserBuffs()) is False


def test_select_cards_fails_when_rarity_has_no_cards_in_pool(
    draw: GachaDrawService,
) -> None:
    with pytest.raises(LookupError, match="нет карт"):
        draw.select_cards([], [make_rarity(3, "S")], UserBuffs())


@pytest.mark.asyncio
async def test_duplicate_of_existing_shiny_card_keeps_shiny() -> None:
    reward = GachaRewardService(GACHA_CONFIG)
    card = make_card(20, 5, shiny=True)
    user_card = SimpleNamespace(card_id=20, quantity=1, shiny=True)
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[user_card])

    result = await reward.grant_cards(
        session,
        CardsResult(cards=(CardResult(card=card, shiny=False),)),
        user_id=1,
    )

    assert list(result) == [(card, True)]
    assert user_card.quantity == 2
    session.scalars.assert_awaited_once()


@pytest.mark.asyncio
async def test_grant_yens_adds_base_and_buff_to_balance() -> None:
    # Стандартный баннер: базовые йены за карты + бафф на йены.
    reward = GachaRewardService(GACHA_CONFIG)
    card = make_card(21, 3, value=100)
    user = SimpleNamespace(id=1, balance=0)

    base_yens, buff_yens = await reward.grant_yens(
        user=user,
        cards=CardsResult(cards=(CardResult(card=card, shiny=True),)),
        buffs=UserBuffs(yen=1.5),
        is_seasonal=False,
    )

    assert (base_yens, buff_yens) == (150, 75)
    assert user.balance == 225


@pytest.mark.asyncio
async def test_grant_yens_skips_seasonal_banner() -> None:
    # Сезонный баннер: открытие только тратит валюту, начислений нет.
    reward = GachaRewardService(GACHA_CONFIG)
    card = make_card(22, 3, value=100)
    user = SimpleNamespace(id=1, balance=0)

    result = await reward.grant_yens(
        user=user,
        cards=CardsResult(cards=(CardResult(card=card, shiny=False),)),
        buffs=UserBuffs(),
        is_seasonal=True,
    )

    assert result == (0, 0)
    assert user.balance == 0


@pytest.mark.asyncio
async def test_open_banner_rejects_nonpositive_amount_before_opening_session() -> None:
    sessionmaker = MagicMock()
    gacha = GachaService(sessionmaker)

    with pytest.raises(InvalidOpenAmountError, match="больше нуля"):
        await gacha.open_banner(banner_id=1, user_id=1, amount=0)

    sessionmaker.begin.assert_not_called()


@pytest.mark.asyncio
async def test_charge_applies_vip_discount_to_seasonal_banner() -> None:
    gacha = GachaService(MagicMock())
    discounted = int(
        GACHA_CONFIG.open_cost * (1 - Settings.vip.seasonal_banner_discount)
    )
    user = SimpleNamespace(
        balance=discounted * 2,
        next_open_at=None,
        vip=SimpleNamespace(id=1),
    )

    await gacha._charge(user=user, banner_id=2, amount=2, now=datetime.now(UTC))

    assert user.balance == 0


@pytest.mark.asyncio
async def test_charge_rejects_insufficient_funds_without_touching_balance() -> None:
    gacha = GachaService(MagicMock())
    user = SimpleNamespace(balance=1, next_open_at=None, vip=None)

    with pytest.raises(InsufficientFundsError):
        await gacha._charge(user=user, banner_id=2, amount=1, now=datetime.now(UTC))

    assert user.balance == 1


@pytest.mark.asyncio
async def test_charge_rejects_standard_banner_limit() -> None:
    gacha = GachaService(MagicMock())
    user = SimpleNamespace(balance=100, next_open_at=None, vip=None)

    with pytest.raises(StandardBannerLimitError):
        await gacha._charge(
            user=user,
            banner_id=GACHA_CONFIG.standard_banner_id,
            amount=2,
            now=datetime.now(UTC),
        )

    assert user.balance == 100


@pytest.mark.asyncio
async def test_charge_rejects_standard_banner_cooldown() -> None:
    gacha = GachaService(MagicMock())
    now = datetime.now(UTC)
    user = SimpleNamespace(
        balance=100,
        next_open_at=now + timedelta(hours=1),
        vip=None,
    )

    with pytest.raises(StandardBannerCooldownError):
        await gacha._charge(
            user=user,
            banner_id=GACHA_CONFIG.standard_banner_id,
            amount=1,
            now=now,
        )

    assert user.balance == 100
