from datetime import UTC, datetime

from app.domain.time_windows import clock_time, due_label

NOW = datetime(2026, 12, 22, 8, 0, tzinfo=UTC)  # Tue 22 Dec, 10:00 in Cairo
CAIRO = "Africa/Cairo"


def test_clock_time():
    assert clock_time(datetime(2026, 1, 1, 0, 5)) == "12:05 AM"
    assert clock_time(datetime(2026, 1, 1, 14, 30)) == "2:30 PM"


def test_labels_use_the_students_own_day():
    assert due_label(datetime(2026, 12, 22, 12, 30, tzinfo=UTC), NOW, CAIRO) == "Today at 2:30 PM"
    # 23:30 UTC on the 22nd is already the 23rd in Cairo.
    assert due_label(datetime(2026, 12, 22, 23, 30, tzinfo=UTC), NOW, CAIRO).startswith("Tomorrow")
    assert due_label(datetime(2026, 12, 23, 9, 0, tzinfo=UTC), NOW, CAIRO, all_day=True) == (
        "Tomorrow"
    )


def test_further_dates():
    assert due_label(datetime(2026, 12, 25, 7, 0, tzinfo=UTC), NOW, CAIRO) == (
        "In 3 days (Fri 25 Dec at 9:00 AM)"
    )
    assert due_label(datetime(2027, 1, 4, 7, 0, tzinfo=UTC), NOW, CAIRO, True) == "On Mon 4 Jan"
    assert due_label(datetime(2026, 12, 21, 7, 0, tzinfo=UTC), NOW, CAIRO, True) == "Yesterday"
    assert due_label(datetime(2026, 12, 18, 7, 0, tzinfo=UTC), NOW, CAIRO, True) == (
        "4 days ago (Fri 18 Dec)"
    )
