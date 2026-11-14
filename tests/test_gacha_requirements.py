from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from animecards.backend.bot.settings import Settings
from animecards.backend.services.gachaservice import GachaService


def make_service(user: SimpleNamespace, banner_id: int) -> GachaService:
    session = MagicMock()
    session.scalar = AsyncMock(
        side_effect=[user, SimpleNamespace(id=banner_id)] * 10
    )
    service = GachaService(MagicMock())

    @asynccontextmanager
    async def session_context():
        yield session

    service.session = session_context
    return service


@pytest.mark.asyncio
async def test_season_banner_requires_cost_for_each_open() -> None:
    cost = Settings.gacha.open_cost
    service = make_service(
        SimpleNamespace(balance=cost * 2, next_open_at=None),
        banner_id=2,
    )

    assert await service.check_req(2, 1, amount=2)
    assert not await service.check_req(2, 1, amount=3)


@pytest.mark.asyncio
async def test_standard_banner_allows_one_open_when_cooldown_has_expired() -> None:
    service = make_service(
        SimpleNamespace(
            balance=0,
            next_open_at=datetime.now(timezone.utc) - timedelta(seconds=1),
        ),
        banner_id=Settings.gacha.standard_banner_id,
    )

    assert await service.check_req(Settings.gacha.standard_banner_id, 1)
    assert not await service.check_req(
        Settings.gacha.standard_banner_id, 1, amount=2
    )


@pytest.mark.asyncio
async def test_standard_banner_rejects_open_during_cooldown() -> None:
    service = make_service(
        SimpleNamespace(
            balance=0,
            next_open_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ),
        banner_id=Settings.gacha.standard_banner_id,
    )

    assert not await service.check_req(Settings.gacha.standard_banner_id, 1)


def test_standard_cooldown_depends_on_utc_weekday() -> None:
    weekday = datetime(2026, 11, 13, tzinfo=timezone.utc)
    weekend = datetime(2026, 11, 14, tzinfo=timezone.utc)

    assert GachaService._standard_cooldown(weekday) == timedelta(hours=3)
    assert GachaService._standard_cooldown(weekend) == timedelta(hours=2)
