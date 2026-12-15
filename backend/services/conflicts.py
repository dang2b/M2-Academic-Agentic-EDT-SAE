"""Hard constraints checked before a class is written."""
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from models.rooms import Room
from repositories import availability, base
from repositories.availability import CANCELLED, Window
from repositories.groups import count_students, related_ids

Conflict = dict[str, Any]


@dataclass(frozen=True)
class Booking:
    """A class as it would be once written."""

    window: Window
    room_id: int | None
    teacher_ids: Sequence[int]
    group_ids: Sequence[int]
    status: str = "PLANNED"


def _double_booking(kind: str, resource_id: int, session_id: int, label: str) -> Conflict:
    return {
        "type": kind,
        "resource_id": resource_id,
        "conflicting_session_id": session_id,
        "message": f"{label} {resource_id} déjà occupé(e) par la séance {session_id}",
    }


def _unavailable(kind: str, resource_id: int, unavailability_id: int, label: str, reason: str | None) -> Conflict:
    return {
        "type": kind,
        "resource_id": resource_id,
        "unavailability_id": unavailability_id,
        "message": f"{label} {resource_id} indisponible ({reason or 'sans motif'})",
    }


def _room_conflicts(session: Session, booking: Booking) -> list[Conflict]:
    room_id = booking.room_id
    if room_id is None:
        return []
    conflicts = [
        _double_booking("room_double_booking", room_id, row.session_id, "Salle")
        for row in availability.room_sessions(session, [room_id], booking.window)
    ]
    conflicts += [
        _unavailable("room_unavailable", room_id, row.unavailability_id, "Salle", row.reason)
        for row in availability.room_unavailabilities(session, [room_id], booking.window)
    ]
    return conflicts + _capacity_conflicts(session, room_id, booking.group_ids)


def _capacity_conflicts(session: Session, room_id: int, group_ids: Sequence[int]) -> list[Conflict]:
    room = base.get(session, Room, room_id)
    students = count_students(session, group_ids)
    if room is None or students <= room.capacity:
        return []
    message = f"Capacité de la salle insuffisante ({room.capacity} places pour {students} étudiants)"
    return [{"type": "room_capacity_exceeded", "resource_id": room_id, "message": message}]


def _teacher_conflicts(session: Session, booking: Booking) -> list[Conflict]:
    conflicts = [
        _double_booking("teacher_double_booking", row.resource_id, row.session_id, "Enseignant")
        for row in availability.teacher_sessions(session, booking.teacher_ids, booking.window)
    ]
    conflicts += [
        _unavailable("teacher_unavailable", row.resource_id, row.unavailability_id, "Enseignant", row.reason)
        for row in availability.user_unavailabilities(session, booking.teacher_ids, booking.window)
    ]
    return conflicts


def _group_conflicts(session: Session, booking: Booking) -> list[Conflict]:
    related = related_ids(session, booking.group_ids)
    return [
        _double_booking("group_double_booking", row.resource_id, row.session_id, "Groupe")
        for row in availability.group_sessions(session, related, booking.window)
    ]


def find_conflicts(session: Session, booking: Booking) -> list[Conflict]:
    if booking.status == CANCELLED:
        return []
    return [
        *_room_conflicts(session, booking),
        *_teacher_conflicts(session, booking),
        *_group_conflicts(session, booking),
    ]
