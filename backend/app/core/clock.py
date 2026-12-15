"""The single source of "now". Tests swap in FrozenClock to control time."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)

    def today_for(self, tz: str) -> date:
        return self.now().astimezone(ZoneInfo(tz)).date()


class FrozenClock(Clock):
    """A clock that only moves when told to. For tests."""

    def __init__(self, at: datetime):
        if at.tzinfo is None:
            raise ValueError("FrozenClock needs a timezone-aware datetime")
        self._now = at

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta
