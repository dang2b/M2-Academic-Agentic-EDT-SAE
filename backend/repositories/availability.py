"""What already occupies rooms, teachers and groups over a time window."""
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, Row, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from models.rooms import RoomUnavailability
from models.sessions import CourseSession, SessionGroup, SessionTeacher, UserUnavailability

CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime
    ignored_session_id: int | None = None  # the class being moved never conflicts with itself


def _overlapping_sessions(window: Window) -> list[ColumnElement[bool]]:
    conditions = [
        CourseSession.status != CANCELLED,
        CourseSession.start_time < window.end,
        CourseSession.end_time > window.start,
    ]
    if window.ignored_session_id is not None:
        conditions.append(CourseSession.id != window.ignored_session_id)
    return conditions


def _booked(
    session: Session,
    resource: InstrumentedAttribute[int],
    link: type | None,
    resource_ids: Collection[int],
    window: Window,
) -> Sequence[Row]:
    statement = select(
        resource.label("resource_id"),
        CourseSession.id.label("session_id"),
        CourseSession.start_time,
        CourseSession.end_time,
    ).select_from(CourseSession)
    if link is not None:
        statement = statement.join(link, link.session_id == CourseSession.id)
    statement = statement.where(resource.in_(resource_ids), *_overlapping_sessions(window))
    return session.execute(statement.order_by(CourseSession.id)).all()


def room_sessions(session: Session, room_ids: Collection[int], window: Window) -> Sequence[Row]:
    return _booked(session, CourseSession.room_id, None, room_ids, window)


def teacher_sessions(session: Session, teacher_ids: Collection[int], window: Window) -> Sequence[Row]:
    return _booked(session, SessionTeacher.teacher_id, SessionTeacher, teacher_ids, window)


def group_sessions(session: Session, group_ids: Collection[int], window: Window) -> Sequence[Row]:
    return _booked(session, SessionGroup.group_id, SessionGroup, group_ids, window)


def _unavailable(
    session: Session,
    model: type[RoomUnavailability] | type[UserUnavailability],
    resource: InstrumentedAttribute[int],
    resource_ids: Collection[int],
    window: Window,
) -> Sequence[Row]:
    statement = select(
        resource.label("resource_id"),
        model.id.label("unavailability_id"),
        model.reason,
        model.start_time,
        model.end_time,
    ).where(resource.in_(resource_ids), model.start_time < window.end, model.end_time > window.start)
    return session.execute(statement.order_by(model.id)).all()


def room_unavailabilities(session: Session, room_ids: Collection[int], window: Window) -> Sequence[Row]:
    return _unavailable(session, RoomUnavailability, RoomUnavailability.room_id, room_ids, window)


def user_unavailabilities(session: Session, user_ids: Collection[int], window: Window) -> Sequence[Row]:
    return _unavailable(session, UserUnavailability, UserUnavailability.user_id, user_ids, window)
