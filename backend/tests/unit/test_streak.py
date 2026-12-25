from datetime import date, timedelta

from app.domain.streak import (
    DayCounts,
    compute_streak,
    counts,
    is_qualifying_day,
    last_week,
    longest_streak,
    study_days,
)

TODAY = date(2026, 12, 21)


def _days(*back: int) -> list[date]:
    return [TODAY - timedelta(days=n) for n in back]


def test_no_study_no_streak():
    info = compute_streak([], TODAY)
    assert info.current == 0 and not info.today_done


def test_counts_days_in_a_row_up_to_today():
    info = compute_streak(_days(0, 1, 2, 4), TODAY)
    assert info.current == 3 and info.today_done


def test_today_is_still_open():
    # Studied yesterday and the day before, not yet today: still a 2-day streak.
    info = compute_streak(_days(1, 2), TODAY)
    assert info.current == 2 and not info.today_done


def test_a_missed_day_breaks_it():
    assert compute_streak(_days(2, 3, 4), TODAY).current == 0


def test_last_week_is_seven_days_oldest_first():
    week = last_week(_days(0, 3, 9), TODAY)
    assert [d for d, _ in week] == _days(6, 5, 4, 3, 2, 1, 0)
    assert [on for _, on in week] == [False, False, False, True, False, False, True]


def test_a_study_day_needs_a_quiz_ten_reviews_or_ten_minutes():
    assert is_qualifying_day(minutes=10, quizzes=0, reviews=0)
    assert is_qualifying_day(minutes=0, quizzes=1, reviews=0)
    assert is_qualifying_day(minutes=0, quizzes=0, reviews=10)
    assert not is_qualifying_day(minutes=9.9, quizzes=0, reviews=9)


def test_one_answer_counts_only_before_study_time_was_timed():
    day = DayCounts(answers=1)
    assert counts(day, timed=False)
    assert not counts(day, timed=True)
    assert counts(DayCounts(tutor=1), timed=False)
    assert counts(DayCounts(seconds=600), timed=True)
    assert not counts(DayCounts(seconds=599, reviews=9, answers=30), timed=True)


def test_days_before_timing_keep_the_old_rule():
    first_timed = TODAY - timedelta(days=1)
    days = {
        TODAY - timedelta(days=3): DayCounts(answers=2),  # old rule: counts
        TODAY - timedelta(days=2): DayCounts(tutor=1),  # old rule: counts
        TODAY - timedelta(days=1): DayCounts(answers=5),  # timed, too little
        TODAY: DayCounts(seconds=900),
    }
    assert study_days(days, first_timed) == set(_days(3, 2, 0))
    assert study_days(days, None) == set(_days(3, 2, 1, 0))


def test_longest_streak_finds_the_longest_run():
    assert longest_streak([]) == 0
    assert longest_streak(_days(0)) == 1
    assert longest_streak(_days(0, 1, 5, 6, 7, 8, 12, 13)) == 4
