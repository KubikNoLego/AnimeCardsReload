from datetime import UTC, datetime, timedelta

from animecards.backend.bot.utils.time_format import next_open


def test_next_open_accepts_naive_utc_datetime() -> None:
    past = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)

    assert next_open(past) == "✅"


def test_next_open_accepts_timezone_aware_datetime() -> None:
    past = datetime.now(UTC) - timedelta(minutes=1)

    assert next_open(past) == "✅"


def test_next_open_accepts_none() -> None:
    assert next_open(None) == "✅"
