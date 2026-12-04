"""Loads what the available slots of a class are computed from."""
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import Row
from sqlalchemy.orm import Session

from models.rooms import Room
from models.sessions import CourseSession
from repositories import availability, sessions
from repositories.availability import Window
from repositories.groups import count_students, related_ids
from repositories.rooms import rooms_with_capacity
from services.slots import Calendar, Interval, Occupancy, Slot, compute_slots


@dataclass(frozen=True)
class Proposal:
    needed_capacity: int
    rooms: Sequence[Room]
    slots: list[Slot]


def _intervals(rows: Sequence[Row]) -> list[Interval]:
    return [(row.start_time, row.end_time) for row in rows]


def _room_occupancy(session: Session, rooms: Sequence[Room], window: Window) -> dict[int, list[Interval]]:
    ids = [room.id for room in rooms]
    busy: dict[int, list[Interval]] = defaultdict(list)
    rows = [
        *availability.room_sessions(session, ids, window),
        *availability.room_unavailabilities(session, ids, window),
    ]
    for row in rows:
        busy[row.resource_id].append((row.start_time, row.end_time))
    return {room_id: busy[room_id] for room_id in ids}


def propose_slots(
    session: Session, course: CourseSession, calendar: Calendar, duration: timedelta, step: timedelta
) -> Proposal:
    # One query per kind of constraint over the whole range, never one per slot
    window = Window(*calendar.span(), ignored_session_id=course.id)
    teachers = sessions.teacher_ids(session, course.id)
    groups = sessions.group_ids(session, course.id)
    needed = count_students(session, groups)
    rooms = rooms_with_capacity(session, needed)
    occupancy = Occupancy(
        teachers=_intervals(availability.teacher_sessions(session, teachers, window))
        + _intervals(availability.user_unavailabilities(session, teachers, window)),
        groups=_intervals(availability.group_sessions(session, related_ids(session, groups), window)),
        rooms=_room_occupancy(session, rooms, window),
    )
    return Proposal(needed, rooms, compute_slots(calendar, duration, step, occupancy))
