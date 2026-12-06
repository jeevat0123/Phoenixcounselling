"""The current time, in one place so that tests can control it.

Times are stored in UTC. "Today" and date filters follow the practice's own timezone.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

PRACTICE_TIMEZONE = ZoneInfo("Asia/Kolkata")


def now() -> datetime:
    return datetime.now(UTC)


def today() -> date:
    return now().astimezone(PRACTICE_TIMEZONE).date()


def start_of_day(day: date) -> datetime:
    return datetime.combine(day, time(), PRACTICE_TIMEZONE).astimezone(UTC)


def end_of_day(day: date) -> datetime:
    """The first moment after the day."""
    return start_of_day(day + timedelta(days=1))
