"""Dates as a student reads them, in their own time zone (plan §8.11)."""

from datetime import datetime
from zoneinfo import ZoneInfo

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def clock_time(dt: datetime) -> str:
    """2:30 PM"""
    hour = dt.hour % 12 or 12
    return f"{hour}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


def due_label(due_at: datetime, now: datetime, tz: str, all_day: bool = False) -> str:
    """ "Today at 2:30 PM", "Tomorrow", "In 3 days (Thu 25 Dec)", "Yesterday",
    "4 days ago": the countdown shown in reminders and to the chat."""
    zone = ZoneInfo(tz)
    local = due_at.astimezone(zone)
    days = (local.date() - now.astimezone(zone).date()).days
    at = "" if all_day else f" at {clock_time(local)}"
    day = f"{WEEKDAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]}"
    if days == 0:
        return f"Today{at}"
    if days == 1:
        return f"Tomorrow{at}"
    if days == -1:
        return f"Yesterday{at}"
    if days < 0:
        return f"{-days} days ago ({day})"
    if days < 7:
        return f"In {days} days ({day}{at})"
    return f"On {day}{at}"
