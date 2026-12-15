"""Which slots a class could be moved to. Pure computation over already loaded intervals."""
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo

Interval = tuple[datetime, datetime]


@dataclass(frozen=True)
class Calendar:
    """Opening hours of the days to examine, in the zone of the school."""

    first_day: date
    last_day: date
    day_start_hour: int
    day_end_hour: int  # 24 means midnight
    zone: tzinfo
    include_weekends: bool = False

    def days(self) -> Iterator[date]:
        day = self.first_day
        while day <= self.last_day:
            if self.include_weekends or day.weekday() < 5:
                yield day
            day += timedelta(days=1)

    def opening(self, day: date) -> Interval:
        start = datetime.combine(day, time(self.day_start_hour), tzinfo=self.zone)
        if self.day_end_hour == 24:
            return start, datetime.combine(day + timedelta(days=1), time(0), tzinfo=self.zone)
        return start, datetime.combine(day, time(self.day_end_hour), tzinfo=self.zone)

    def span(self) -> Interval:
        return self.opening(self.first_day)[0], self.opening(self.last_day)[1]


@dataclass(frozen=True)
class Occupancy:
    teachers: Sequence[Interval]
    groups: Sequence[Interval]
    rooms: Mapping[int, Sequence[Interval]]  # every room large enough, with its busy intervals


@dataclass(frozen=True)
class Slot:
    start_time: datetime
    end_time: datetime
    available: bool
    available_room_ids: list[int]
    conflicts: list[str]


def _busy(intervals: Sequence[Interval], start: datetime, end: datetime) -> bool:
    return any(start < busy_end and end > busy_start for busy_start, busy_end in intervals)


def _evaluate(start: datetime, end: datetime, occupancy: Occupancy) -> Slot:
    conflicts = []
    if _busy(occupancy.teachers, start, end):
        conflicts.append("teacher_conflict")
    if _busy(occupancy.groups, start, end):
        conflicts.append("group_conflict")
    free = [room_id for room_id, intervals in occupancy.rooms.items() if not _busy(intervals, start, end)]
    if not free:
        conflicts.append("no_room_available")
    return Slot(start, end, not conflicts, [] if conflicts else free, conflicts)


def compute_slots(calendar: Calendar, duration: timedelta, step: timedelta, occupancy: Occupancy) -> list[Slot]:
    slots = []
    for day in calendar.days():
        start, closing = calendar.opening(day)
        while start + duration <= closing:
            slots.append(_evaluate(start, start + duration, occupancy))
            start += step
    return slots
