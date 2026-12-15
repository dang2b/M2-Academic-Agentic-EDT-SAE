"""Scheduled classes (table `sessions`) with their teachers and groups."""
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session, aliased, joinedload, selectinload

from models.pedagogy import Group, SessionType, StudentGroup, Subject
from models.sessions import CourseSession, SessionGroup, SessionTeacher
from pagination import Page
from repositories.base import page_of

FULL = (
    joinedload(CourseSession.subject),
    joinedload(CourseSession.session_type),
    joinedload(CourseSession.room),
    selectinload(CourseSession.teachers).joinedload(SessionTeacher.teacher),
    selectinload(CourseSession.groups).joinedload(SessionGroup.group),
)
PLANNING_LOCK = 0x45445400  # arbitrary key of the advisory lock guarding timetable writes


@dataclass(frozen=True)
class SessionFilters:
    program_id: int | None = None
    semester_id: int | None = None
    subject_id: int | None = None
    group_id: int | None = None
    teacher_id: int | None = None
    room_id: int | None = None
    session_type: str | None = None
    session_type_id: int | None = None
    status: str | None = None
    start: datetime | None = None
    end: datetime | None = None


def _of_subjects(**criteria: int):
    return CourseSession.subject_id.in_(select(Subject.id).filter_by(**criteria))


def _of_type(code: str):
    types = select(SessionType.id).where(func.upper(SessionType.code) == code.upper())
    return CourseSession.session_type_id.in_(types)


_CONDITIONS = {
    "program_id": lambda v: _of_subjects(program_id=v),
    "semester_id": lambda v: _of_subjects(semester_id=v),
    "subject_id": lambda v: CourseSession.subject_id == v,
    "group_id": lambda v: CourseSession.id.in_(select(SessionGroup.session_id).filter_by(group_id=v)),
    "teacher_id": lambda v: CourseSession.id.in_(select(SessionTeacher.session_id).filter_by(teacher_id=v)),
    "room_id": lambda v: CourseSession.room_id == v,
    "session_type": _of_type,
    "session_type_id": lambda v: CourseSession.session_type_id == v,
    "status": lambda v: CourseSession.status == v,
    "start": lambda v: CourseSession.end_time > v,
    "end": lambda v: CourseSession.start_time < v,
}


def list_sessions(session: Session, filters: SessionFilters, page: Page) -> Sequence[CourseSession]:
    conditions = [_CONDITIONS[name](value) for name, value in vars(filters).items() if value is not None]
    statement = (
        select(CourseSession)
        .options(*FULL)
        .where(*conditions)
        .order_by(CourseSession.start_time, CourseSession.id)
    )
    return page_of(session, statement.execution_options(populate_existing=True), page)


def get_full(session: Session, session_id: int) -> CourseSession | None:
    # populate_existing: teachers and groups may have just been rewritten
    return session.get(CourseSession, session_id, options=FULL, populate_existing=True)


def student_totals(session: Session, session_ids: Collection[int]) -> dict[int, int]:
    """Distinct students per class, subgroups included, in a single query for the whole list."""
    start = select(SessionGroup.session_id, SessionGroup.group_id).where(SessionGroup.session_id.in_(session_ids))
    tree = start.cte("attending", recursive=True)
    child = aliased(Group)
    tree = tree.union(select(tree.c.session_id, child.id).join(child, child.parent_group_id == tree.c.group_id))
    statement = (
        select(tree.c.session_id, func.count(StudentGroup.user_id.distinct()))
        .join(StudentGroup, StudentGroup.group_id == tree.c.group_id)
        .group_by(tree.c.session_id)
    )
    return dict(session.execute(statement).tuples().all())


def lock_planning(session: Session) -> None:
    """Serialises timetable writes until the transaction ends.

    Without it, two concurrent requests could both pass the conflict check and book the same
    room, teacher or group.
    """
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": PLANNING_LOCK})


def teacher_ids(session: Session, session_id: int) -> list[int]:
    return list(session.scalars(select(SessionTeacher.teacher_id).filter_by(session_id=session_id)))


def group_ids(session: Session, session_id: int) -> list[int]:
    return list(session.scalars(select(SessionGroup.group_id).filter_by(session_id=session_id)))


def set_teachers(session: Session, session_id: int, teachers: Mapping[int, bool]) -> None:
    """Replaces the teachers; the mapping goes from teacher id to "is primary"."""
    session.execute(delete(SessionTeacher).where(SessionTeacher.session_id == session_id))
    session.add_all(
        SessionTeacher(session_id=session_id, teacher_id=teacher_id, is_primary=primary)
        for teacher_id, primary in teachers.items()
    )
    session.flush()


def set_groups(session: Session, session_id: int, ids: Sequence[int]) -> None:
    session.execute(delete(SessionGroup).where(SessionGroup.session_id == session_id))
    session.add_all(SessionGroup(session_id=session_id, group_id=group_id) for group_id in ids)
    session.flush()
