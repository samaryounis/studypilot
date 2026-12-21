"""Spaced repetition, SM-2 (spec §4.7). Pure: no database, no clock.

Every review gets a quality from 0 to 5. Below 3 the item starts over
(again tomorrow). Otherwise the gap grows: 1 day, then 6 days, then the last
gap times the item's ease factor. The ease factor goes down a little for hard
items and up for easy ones, never below 1.3."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

Rating = Literal["again", "hard", "good", "easy"]

# The student's own rating of a card.
QUALITY: dict[Rating, int] = {"again": 1, "hard": 3, "good": 4, "easy": 5}
# A quiz question in review, checked by code (spec: wrong=1, partial=3, correct=4).
QUIZ_QUALITY = {"wrong": 1, "partially_correct": 3, "correct": 4}

START_EASE = 2.5
MIN_EASE = 1.3
MAX_NEW_PER_DAY = 30  # cards first shown in one day
MAX_DUE_SHOWN = 50  # items in one review session


@dataclass(frozen=True)
class SrsState:
    ease_factor: float = START_EASE
    interval_days: int = 0
    repetitions: int = 0


def schedule(state: SrsState, quality: int) -> SrsState:
    """The item's state after a review of this quality (0–5)."""
    if not 0 <= quality <= 5:
        raise ValueError("quality must be 0..5")
    gap = 5 - quality
    ease = max(MIN_EASE, round(state.ease_factor + 0.1 - gap * (0.08 + gap * 0.02), 2))
    if quality < 3:
        return SrsState(ease, 1, 0)
    repetitions = state.repetitions + 1
    if repetitions == 1:
        interval = 1
    elif repetitions == 2:
        interval = 6
    else:
        interval = max(1, round(state.interval_days * state.ease_factor))
    return SrsState(ease, interval, repetitions)


def day_start(now: datetime, tz: str) -> datetime:
    """Midnight of the student's current day, in their time zone."""
    zone = ZoneInfo(tz)
    return datetime.combine(now.astimezone(zone).date(), time(), tzinfo=zone)


def due_at(now: datetime, tz: str, interval_days: int) -> datetime:
    """Due at the start of the day `interval_days` from today, so a card
    reviewed late at night is ready first thing on its day."""
    return day_start(now, tz) + timedelta(days=interval_days)


def local_date(moment: datetime, tz: str) -> date:
    return moment.astimezone(ZoneInfo(tz)).date()
