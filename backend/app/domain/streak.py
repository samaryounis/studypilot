"""Streak rules (spec §5.6, F16). Plain code, no I/O.

A study day, in the student's own timezone, is one where they finished a quiz
or a mock exam, reviewed 10 cards, or studied for 10 active minutes. A day
stays open until local midnight, so a streak that reached yesterday is alive.

Study time is only known from the day the site started timing it for the
student. Days before that count the way they did then (any answer, or a
question to the tutor), so a streak earned before this rule is kept.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

WEEK = 7
QUALIFYING_MINUTES = 10
QUALIFYING_REVIEWS = 10
QUALIFYING_QUIZZES = 1  # quizzes and mock exams finished


@dataclass(frozen=True)
class DayCounts:
    """What the student did on one local day, in all their courses."""

    seconds: int = 0  # active study time
    quizzes: int = 0  # quizzes and mock exams finished
    reviews: int = 0  # review cards answered
    answers: int = 0  # questions answered anywhere
    tutor: int = 0  # questions asked to the tutor


@dataclass(frozen=True)
class StreakInfo:
    current: int  # days in a row, up to today (or yesterday while today is open)
    today_done: bool


def is_qualifying_day(minutes: float, quizzes: int, reviews: int) -> bool:
    """The three-way rule: 10 active minutes, a finished quiz, or 10 reviews."""
    return (
        minutes >= QUALIFYING_MINUTES
        or quizzes >= QUALIFYING_QUIZZES
        or reviews >= QUALIFYING_REVIEWS
    )


def counts(day: DayCounts, timed: bool) -> bool:
    """Whether the day counts for the streak. `timed`: study time was being
    timed for the student on that day."""
    if is_qualifying_day(day.seconds / 60, day.quizzes, day.reviews):
        return True
    return not timed and (day.answers > 0 or day.tutor > 0)


def study_days(days: Mapping[date, DayCounts], timed_from: date | None) -> set[date]:
    """The days that count. `timed_from`: the first day the student's study
    time was timed, None while it never was."""
    return {
        day
        for day, done in days.items()
        if counts(done, timed=timed_from is not None and day >= timed_from)
    }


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


def longest_streak(active_days: Iterable[date]) -> int:
    """The most days in a row ever."""
    days = set(active_days)
    best = 0
    for day in days:
        if day - timedelta(days=1) in days:
            continue  # not the first day of a run
        length = 1
        while day + timedelta(days=length) in days:
            length += 1
        best = max(best, length)
    return best


def last_week(active_days: Iterable[date], today: date) -> list[tuple[date, bool]]:
    """The last seven days, oldest first, each marked studied or not."""
    days = set(active_days)
    start = today - timedelta(days=WEEK - 1)
    return [(start + timedelta(days=i), start + timedelta(days=i) in days) for i in range(WEEK)]
