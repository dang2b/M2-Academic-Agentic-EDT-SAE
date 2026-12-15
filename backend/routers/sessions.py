"""Scheduled classes: filtered reading, and writing with conflict detection and audit."""
from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import TEACHER, CurrentUserDep, StaffDep
from errors import check_period, found, get_or_404, unprocessable
from models.pedagogy import SessionType, Subject
from models.rooms import Room
from models.sessions import CourseSession
from pagination import PageDep
from repositories import audit, base, groups, personal, rooms, sessions
from repositories.availability import Window
from repositories.users import ids_with_role
from schemas.rooms import RoomEquipmentOut
from schemas.sessions import (
    NoteOut,
    SessionCreate,
    SessionDetailOut,
    SessionOut,
    SessionStatus,
    SessionTeacherIn,
    SessionUpdate,
    session_out,
)
from services.conflicts import Booking, find_conflicts

router = APIRouter(prefix="/sessions", tags=["sessions"])

_REFERENCES = (
    ("subject_id", Subject, "Matière"),
    ("session_type_id", SessionType, "Type de séance"),
    ("room_id", Room, "Salle"),
)


def _filters(
    program_id: int | None = None,
    semester_id: int | None = None,
    subject_id: int | None = None,
    group_id: int | None = None,
    teacher_id: int | None = None,
    room_id: int | None = None,
    session_type: Annotated[str | None, Query(description="Code : CM, TD, TP, EXAM…")] = None,
    session_type_id: int | None = None,
    session_status: Annotated[SessionStatus | None, Query(alias="status")] = None,
    start: Annotated[AwareDatetime | None, Query(description="Début de plage (chevauchement)")] = None,
    end: Annotated[AwareDatetime | None, Query(description="Fin de plage (chevauchement)")] = None,
) -> sessions.SessionFilters:
    return sessions.SessionFilters(
        program_id, semester_id, subject_id, group_id, teacher_id, room_id,
        session_type, session_type_id, session_status, start, end,
    )


def _check_references(session: Session, values: dict[str, Any]) -> None:
    for name, model, label in _REFERENCES:
        if values.get(name) is not None:
            get_or_404(session, model, values[name], label)


def _check_teachers(session: Session, ids: Sequence[int]) -> None:
    invalid = set(ids) - ids_with_role(session, ids, TEACHER)
    if invalid:
        raise unprocessable(f"Enseignants inexistants ou sans rôle TEACHER : {sorted(invalid)}")


def _check_groups(session: Session, ids: Sequence[int]) -> None:
    invalid = set(ids) - groups.existing_ids(session, ids)
    if invalid:
        raise unprocessable(f"Groupes introuvables : {sorted(invalid)}")


def _teacher_map(teachers: Sequence[SessionTeacherIn]) -> dict[int, bool]:
    return {teacher.teacher_id: teacher.is_primary for teacher in teachers}


def _reject_conflicts(session: Session, booking: Booking) -> None:
    conflicts = find_conflicts(session, booking)
    if conflicts:
        detail = {"message": "Conflit de planification détecté", "conflicts": conflicts}
        raise HTTPException(status.HTTP_409_CONFLICT, detail)


def _read(session: Session, session_id: int) -> SessionOut:
    course = found(sessions.get_full(session, session_id), "Séance")
    return session_out(course, sessions.student_totals(session, [session_id]).get(session_id, 0))


@router.get("", response_model=list[SessionOut])
def list_sessions(
    session: SessionDep,
    page: PageDep,
    _: CurrentUserDep,
    filters: Annotated[sessions.SessionFilters, Depends(_filters)],
) -> list[SessionOut]:
    courses = sessions.list_sessions(session, filters, page)
    totals = sessions.student_totals(session, [course.id for course in courses])
    return [session_out(course, totals.get(course.id, 0)) for course in courses]


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(body: SessionCreate, session: SessionDep, current: StaffDep) -> SessionOut:
    teachers = _teacher_map(body.teachers)
    group_ids = list(dict.fromkeys(body.group_ids))
    values = body.model_dump(exclude={"teachers", "group_ids"})
    sessions.lock_planning(session)
    _check_references(session, values)
    _check_teachers(session, list(teachers))
    _check_groups(session, group_ids)
    window = Window(body.start_time, body.end_time)
    _reject_conflicts(session, Booking(window, body.room_id, list(teachers), group_ids, body.status))
    course = base.add(session, CourseSession(**values))
    sessions.set_teachers(session, course.id, teachers)
    sessions.set_groups(session, course.id, group_ids)
    audit.record(session, current.id, "CREATE", "session", course.id, body.model_dump(mode="json"))
    session.commit()
    return _read(session, course.id)


@router.get("/{session_id}", response_model=SessionDetailOut)
def get_session(session_id: int, session: SessionDep, current: CurrentUserDep) -> SessionDetailOut:
    course = _read(session, session_id)
    links = rooms.all_links(session, course.room_id) if course.room_id is not None else []
    note = personal.get_note(session, current.id, session_id)
    return SessionDetailOut(
        **course.model_dump(),
        room_equipments=[RoomEquipmentOut.model_validate(link) for link in links],
        my_note=NoteOut.model_validate(note) if note else None,
    )


def _new_teachers(session: Session, body: SessionUpdate) -> dict[int, bool] | None:
    """The teachers sent with the update, checked; None if they are left unchanged."""
    if body.teachers is None:
        return None
    teachers = _teacher_map(body.teachers)
    _check_teachers(session, list(teachers))
    return teachers


def _new_groups(session: Session, body: SessionUpdate) -> list[int] | None:
    if body.group_ids is None:
        return None
    ids = list(dict.fromkeys(body.group_ids))
    _check_groups(session, ids)
    return ids


def _booking_after(
    session: Session,
    course: CourseSession,
    changes: dict[str, Any],
    teachers: dict[int, bool] | None,
    group_ids: list[int] | None,
) -> Booking:
    """The class as the update would leave it: what is not sent keeps its current value."""
    window = Window(
        changes.get("start_time", course.start_time),
        changes.get("end_time", course.end_time),
        ignored_session_id=course.id,
    )
    check_period(window.start, window.end)
    return Booking(
        window,
        changes.get("room_id", course.room_id),
        sessions.teacher_ids(session, course.id) if teachers is None else list(teachers),
        sessions.group_ids(session, course.id) if group_ids is None else group_ids,
        changes.get("status", course.status),
    )


@router.put("/{session_id}", response_model=SessionOut)
def update_session(session_id: int, body: SessionUpdate, session: SessionDep, current: StaffDep) -> SessionOut:
    changes = {name: value for name, value in body.changes().items() if name not in ("teachers", "group_ids")}
    sessions.lock_planning(session)
    course = get_or_404(session, CourseSession, session_id, "Séance")
    _check_references(session, changes)
    teachers = _new_teachers(session, body)
    group_ids = _new_groups(session, body)
    _reject_conflicts(session, _booking_after(session, course, changes, teachers, group_ids))
    base.update(session, course, changes)
    if teachers is not None:
        sessions.set_teachers(session, session_id, teachers)
    if group_ids is not None:
        sessions.set_groups(session, session_id, group_ids)
    audit.record(session, current.id, "UPDATE", "session", session_id, body.model_dump(exclude_unset=True, mode="json"))
    session.commit()
    return _read(session, session_id)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, session: SessionDep, current: StaffDep) -> None:
    base.delete(session, get_or_404(session, CourseSession, session_id, "Séance"))
    audit.record(session, current.id, "DELETE", "session", session_id)
    session.commit()
