from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from animecards.backend.services.gachaservice import GACHA_CONFIG, GachaService
from animecards.backend.settings import Settings


def make_service(user: SimpleNamespace, banner_id: int) -> GachaService:
    session = MagicMock()
    session.scalar = AsyncMock(side_effect=[user, SimpleNamespace(id=banner_id)] * 10)
    service = GachaService(MagicMock())

    @asynccontextmanager
    async def session_context():
        yield session

    service.session = session_context
    return service


@pytest.mark.asyncio
async def test_season_banner_requires_cost_for_each_open() -> None:
    cost = GACHA_CONFIG.open_cost
    service = make_service(
        SimpleNamespace(balance=cost * 2, next_open_at=None, vip=None),
        banner_id=2,
    )

    assert await service.check_req(2, 1, amount=2)
    assert not await service.check_req(2, 1, amount=3)


@pytest.mark.asyncio
async def test_season_banner_vip_discount_lowers_required_cost() -> None:
    discounted = int(
        GACHA_CONFIG.open_cost * (1 - Settings.vip.seasonal_banner_discount)
    )
    service = make_service(
        SimpleNamespace(
            balance=discounted * 2,
            next_open_at=None,
            vip=SimpleNamespace(id=1),
        ),
        banner_id=2,
    )

    assert await service.check_req(2, 1, amount=2)
    assert not await service.check_req(2, 1, amount=3)


@pytest.mark.asyncio
async def test_standard_banner_allows_one_open_when_cooldown_has_expired() -> None:
    service = make_service(
        SimpleNamespace(
            balance=0,
            next_open_at=datetime.now(UTC) - timedelta(seconds=1),
        ),
        banner_id=GACHA_CONFIG.standard_banner_id,
    )

    assert await service.check_req(GACHA_CONFIG.standard_banner_id, 1)
    assert not await service.check_req(GACHA_CONFIG.standard_banner_id, 1, amount=2)


@pytest.mark.asyncio
async def test_standard_banner_rejects_open_during_cooldown() -> None:
    service = make_service(
        SimpleNamespace(
            balance=0,
            next_open_at=datetime.now(UTC) + timedelta(hours=1),
        ),
        banner_id=GACHA_CONFIG.standard_banner_id,
    )

    assert not await service.check_req(GACHA_CONFIG.standard_banner_id, 1)


def test_standard_cooldown_depends_on_utc_weekday() -> None:
    weekday = datetime(2026, 11, 13, tzinfo=UTC)
    weekend = datetime(2026, 11, 14, tzinfo=UTC)

    assert GachaService._standard_cooldown(weekday) == timedelta(hours=3)
    assert GachaService._standard_cooldown(weekend) == timedelta(hours=2)
