from datetime import date, timedelta

from app.domain.streak import compute_streak, last_week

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
