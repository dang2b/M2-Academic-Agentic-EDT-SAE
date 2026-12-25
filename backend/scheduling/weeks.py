"""From a semester to one-week problems: teaching weeks, weekly split of the hours, local times.

Pure Python, shared by the two loaders: `real_data` (CSV files) and `repositories.timetable` (database).
"""
import math
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from scheduling.model import TimeGrid

CAMPUS_TZ = ZoneInfo("Europe/Paris")
SESSION_MIN = 90
SHORT_SESSION_MIN = 60
PHASE = 0.6180339887  # golden ratio: spreads the phase of consecutive assignment ids

DateRange = tuple[date, date]  # both ends included


def teaching_weeks(start: date, end: date, breaks: Iterable[DateRange], days: int = 5) -> list[date]:
    """Mondays of the semester weeks that are not entirely inside one break."""
    breaks = list(breaks)
    monday = start - timedelta(days=start.weekday())
    weeks = []
    while monday <= end:
        week = [monday + timedelta(days=i) for i in range(days)]
        if not all(any(a <= d <= b for a, b in breaks) for d in week):
            weeks.append(monday)
        monday += timedelta(days=7)
    return weeks


def closed_days(monday: date, semester: DateRange, periods: Iterable[DateRange], days: int = 5) -> list[int]:
    """Days of the week (0 = Monday) without classes: holidays, breaks, or outside the semester."""
    periods = list(periods)
    dates = [monday + timedelta(days=i) for i in range(days)]
    return [
        i for i, d in enumerate(dates)
        if not semester[0] <= d <= semester[1] or any(a <= d <= b for a, b in periods)
    ]  # fmt: skip


def session_duration(hours: float) -> int:
    return SESSION_MIN if hours >= SESSION_MIN / 60 else SHORT_SESSION_MIN


def sessions_in_week(hours: float, week_index: int, n_weeks: int, assignment_id: int) -> int:
    """Number of sessions of an assignment in a week, exact over the semester (cumulative rounding)."""
    total = max(1, round(hours / (SESSION_MIN / 60)))
    phase = (assignment_id * PHASE) % 1
    return math.floor((week_index + 1) * total / n_weeks + phase) - math.floor(week_index * total / n_weeks + phase)


def to_local(moment: datetime) -> datetime:
    """Wall-clock time on campus, naive: the grid is in local time whatever offset the input carries."""
    return moment.astimezone(CAMPUS_TZ).replace(tzinfo=None) if moment.tzinfo else moment


def to_aware(monday: date, day: int, minutes: int) -> datetime:
    """The inverse of the grid coordinates: an aware datetime, on the right side of a clock change."""
    return datetime.combine(monday + timedelta(days=day), time(minutes // 60, minutes % 60), tzinfo=CAMPUS_TZ)


def clip_to_week(start: datetime, end: datetime, monday: date, grid: TimeGrid) -> list[tuple[int, int, int]]:
    """(day, start_min, end_min) pieces of an interval that fall in the week, within the grid hours."""
    first, last = to_local(start), to_local(end)
    first_min, last_min = grid.blocks[0][0], grid.blocks[-1][1]
    pieces = []
    for day in range(grid.days):
        d = monday + timedelta(days=day)
        lo = max(first, datetime.combine(d, time.min))
        hi = min(last, datetime.combine(d, time.max))
        if lo >= hi:
            continue
        s, e = max(lo.hour * 60 + lo.minute, first_min), min(hi.hour * 60 + hi.minute, last_min)
        if s < e:
            pieces.append((day, s, e))
    return pieces
