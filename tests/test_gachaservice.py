from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from animecards.backend.bot.settings import Settings
from animecards.backend.services.buffsservice import UserBuffs
from animecards.backend.services.gachaservice import GachaService
from animecards.database.models.banners import BannerPity
from animecards.database.models.enums import CardType


def make_rarity(rarity_id: int, name: str, drop_rate: int = 100) -> SimpleNamespace:
    return SimpleNamespace(id=rarity_id, name=name, drop_rate=drop_rate)


@pytest.fixture
def gacha() -> GachaService:
    service = GachaService(MagicMock())
    service.rarities = {
        3: make_rarity(3, "S"),
        4: make_rarity(4, "SR"),
        5: make_rarity(5, "SSR"),
    }
    return service


def test_natural_drop_resets_its_pity_counter(gacha: GachaService) -> None:
    pity = BannerPity(user_id=1, banner_id=1, ssr=2, sr=4, s=6)

    with patch.object(gacha, "roll_rarity", return_value=gacha.rarities[4]):
        rarity = gacha.select_rarity(pity, UserBuffs())

    assert rarity.id == 4
    assert (pity.ssr, pity.sr, pity.s) == (2, 0, 6)


def test_highest_guarantee_takes_priority_and_resets_its_counter(gacha: GachaService) -> None:
    pity = BannerPity(
        user_id=1,
        banner_id=1,
        ssr=Settings.gacha.pity_ssr,
        sr=Settings.gacha.pity_sr,
        s=Settings.gacha.pity_s,
    )

    rarity = gacha.select_rarity(pity, UserBuffs())

    assert rarity.id == Settings.rarities["SSR"]
    assert (pity.ssr, pity.sr, pity.s) == (
        0,
        Settings.gacha.pity_sr,
        Settings.gacha.pity_s,
    )


def test_non_ssr_seasonal_card_is_never_selected_as_shiny(gacha: GachaService) -> None:
    card = SimpleNamespace(
        id=10,
        rarity_id=3,
        card_type=CardType.SEASONAL,
        has_shiny=True,
    )

    with patch.object(gacha, "select_shiny", return_value=True) as shiny_roll:
        selected = gacha.select_cards(
            [card], [gacha.rarities[3]], UserBuffs()
        )

    assert selected == [(card, False)]
    shiny_roll.assert_not_called()


def test_seasonal_ssr_is_duplicated_when_duplicator_is_enabled(gacha: GachaService) -> None:
    card = SimpleNamespace(
        id=11,
        rarity_id=5,
        card_type=CardType.SEASONAL,
        has_shiny=True,
    )

    selected = gacha.select_cards(
        [card], [gacha.rarities[5]], UserBuffs(duplicator=True)
    )

    assert selected == [(card, False), (card, False)]


def test_roll_rejects_invalid_drop_weights(gacha: GachaService) -> None:
    gacha.rarities = {1: make_rarity(1, "C", drop_rate=0)}
    pity = BannerPity(user_id=1, banner_id=1, ssr=0, sr=0, s=0)

    with pytest.raises(ValueError, match="Сумма весов"):
        gacha.roll_rarity(pity)


def test_zero_shiny_chance_never_selects_shiny(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Settings.gacha, "shiny_chance", 0)
    monkeypatch.setattr(
        "animecards.backend.services.gachaservice.random.random",
        lambda: 0,
    )

    assert GachaService(MagicMock()).select_shiny(UserBuffs()) is False


def test_select_cards_fails_when_rarity_has_no_cards_in_pool(
    gacha: GachaService, caplog: pytest.LogCaptureFixture
) -> None:
    with pytest.raises(LookupError, match="Нет карт"):
        gacha.select_cards([], [gacha.rarities[3]], UserBuffs())

    assert "нет карт нужной редкости" in caplog.text


@pytest.mark.asyncio
async def test_duplicate_of_existing_shiny_card_keeps_shiny_price(
    caplog: pytest.LogCaptureFixture,
) -> None:
    gacha = GachaService(MagicMock())
    card = SimpleNamespace(
        id=20,
        card_type=CardType.STANDARD,
        has_shiny=True,
        price=lambda shiny: 150 if shiny else 100,
    )
    user_card = SimpleNamespace(card_id=20, quantity=1, shiny=True)
    session = MagicMock()
    session.scalars = AsyncMock(return_value=[user_card])

    with caplog.at_level("DEBUG", logger="animecards.backend.services.gachaservice"):
        yens, bonus, display_cards = await gacha.grant_cards(
            session,
            [(card, False)],
            is_seasonal=False,
            user_id=1,
        )

    assert (yens, bonus) == (150, 45)
    assert display_cards == [(card, True)]
    assert user_card.quantity == 2
    session.scalars.assert_awaited_once()
    assert "Карты выданы" in caplog.text


@pytest.mark.asyncio
async def test_open_banner_rejects_nonpositive_amount_before_opening_session(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sessionmaker = MagicMock()
    gacha = GachaService(sessionmaker)

    with caplog.at_level("WARNING", logger="animecards.backend.services.gachaservice"):
        with pytest.raises(ValueError, match="больше нуля"):
            await gacha.open_banner(banner_id=1, user_id=1, amount=0)

    sessionmaker.begin.assert_not_called()
    assert "некорректное количество" in caplog.text
