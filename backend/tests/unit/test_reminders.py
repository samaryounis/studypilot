from datetime import UTC, datetime, timedelta

from app.domain.reminders import reminder_time, upcoming_times

NOW = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)
QUIZ = NOW + timedelta(days=3)


def test_before_or_at():
    assert reminder_time(QUIZ, 60, None) == QUIZ - timedelta(hours=1)
    fixed = NOW + timedelta(hours=5)
    assert reminder_time(QUIZ, None, fixed) == fixed
    assert reminder_time(None, 60, None) is None  # an undated task


def test_only_future_reminders_and_no_repeats():
    specs = [(60, None), (24 * 60, None), (5 * 24 * 60, None), (60, None)]
    assert upcoming_times(QUIZ, specs, NOW) == [
        (QUIZ - timedelta(days=1), 24 * 60),
        (QUIZ - timedelta(hours=1), 60),
    ]
