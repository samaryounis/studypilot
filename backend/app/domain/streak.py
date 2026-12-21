"""Streak rules (spec §5.9, simplified for the MVP). Plain code, no I/O.

A day counts when the student studied: answered at least one quiz question or
asked the tutor something. Days are the student's local dates.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

WEEK = 7


@dataclass(frozen=True)
class StreakInfo:
    current: int  # days in a row, up to today (or yesterday while today is open)
    today_done: bool


def compute_streak(active_days: Iterable[date], today: date) -> StreakInfo:
    """Counts back from today. A streak that reached yesterday is still alive:
    today is open until it ends."""
    days = set(active_days)
    today_done = today in days
    day = today if today_done else today - timedelta(days=1)
    current = 0
    while day in days:
        current += 1
        day -= timedelta(days=1)
    return StreakInfo(current=current, today_done=today_done)


def last_week(active_days: Iterable[date], today: date) -> list[tuple[date, bool]]:
    """The last seven days, oldest first, each marked studied or not."""
    days = set(active_days)
    start = today - timedelta(days=WEEK - 1)
    return [(start + timedelta(days=i), start + timedelta(days=i) in days) for i in range(WEEK)]
