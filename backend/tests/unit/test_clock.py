from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.clock import FrozenClock


def test_frozen_clock_returns_fixed_time_and_advances():
    clock = FrozenClock(datetime(2026, 1, 1, 12, 0, tzinfo=UTC))
    assert clock.now() == datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    clock.advance(timedelta(hours=3))
    assert clock.now() == datetime(2026, 1, 1, 15, 0, tzinfo=UTC)


def test_today_for_uses_the_students_timezone():
    # 23:30 UTC on Jan 1 is already Jan 2 in Cairo (UTC+2).
    clock = FrozenClock(datetime(2026, 1, 1, 23, 30, tzinfo=UTC))
    assert clock.today_for("UTC") == date(2026, 1, 1)
    assert clock.today_for("Africa/Cairo") == date(2026, 1, 2)


def test_frozen_clock_rejects_naive_datetime():
    with pytest.raises(ValueError):
        FrozenClock(datetime(2026, 1, 1))
