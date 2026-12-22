"""When reminders fire. Pure: no database, no clock of its own."""

from collections.abc import Iterable
from datetime import datetime, timedelta


def reminder_time(
    target_at: datetime | None, before_minutes: int | None, at: datetime | None
) -> datetime | None:
    """A fixed time, or "this long before" the event or task. None when it
    needs a time the task does not have."""
    if at is not None:
        return at
    if target_at is None or before_minutes is None:
        return None
    return target_at - timedelta(minutes=before_minutes)


def upcoming_times(
    target_at: datetime | None,
    specs: Iterable[tuple[int | None, datetime | None]],
    now: datetime,
) -> list[tuple[datetime, int | None]]:
    """(remind_at, before_minutes) for each spec still ahead, without repeats.
    "1 day before" an event tomorrow morning has already passed: it is
    dropped rather than fired at once."""
    times: dict[datetime, int | None] = {}
    for before, at in specs:
        when = reminder_time(target_at, before, at)
        if when is not None and when > now:
            times.setdefault(when, before)
    return sorted(times.items())
