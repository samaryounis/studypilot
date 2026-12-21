from datetime import UTC, date, datetime

import pytest

from app.domain.srs import QUALITY, SrsState, due_at, local_date, schedule

CAIRO = "Africa/Cairo"


def test_good_answers_space_the_reviews_out():
    state = SrsState()
    gaps = []
    for _ in range(4):
        state = schedule(state, QUALITY["good"])
        gaps.append(state.interval_days)
    assert gaps == [1, 6, 15, 38]  # 6 × 2.5 = 15, 15 × 2.5 = 37.5 → 38
    assert state.ease_factor == 2.5  # "good" (4) leaves the ease as it is


def test_again_starts_over_and_makes_the_item_harder():
    state = SrsState(ease_factor=2.5, interval_days=15, repetitions=3)
    after = schedule(state, QUALITY["again"])
    assert (after.interval_days, after.repetitions) == (1, 0)
    assert after.ease_factor == 1.96  # 2.5 + 0.1 - 4 × (0.08 + 0.08)


def test_easy_grows_the_ease_and_hard_shrinks_it():
    assert schedule(SrsState(), QUALITY["easy"]).ease_factor == 2.6
    assert schedule(SrsState(), QUALITY["hard"]).ease_factor == 2.36


def test_ease_never_drops_below_the_minimum():
    state = SrsState(ease_factor=1.35)
    for _ in range(5):
        state = schedule(state, 0)
    assert state.ease_factor == 1.3


def test_quality_must_be_in_range():
    with pytest.raises(ValueError):
        schedule(SrsState(), 6)


def test_due_at_is_the_start_of_the_students_day():
    late = datetime(2026, 12, 21, 21, 30, tzinfo=UTC)  # 23:30 in Cairo
    due = due_at(late, CAIRO, 1)
    assert local_date(due, CAIRO) == date(2026, 12, 22)
    assert due.astimezone(due.tzinfo).hour == 0
