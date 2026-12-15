"""Personal notes, calendar export tokens and notifications."""
from collections.abc import Collection, Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models.pedagogy import StudentGroup
from models.personal import CalendarSync, Notification, UserSessionNote
from models.sessions import CourseSession, SessionGroup, SessionTeacher
from models.users import User
from pagination import Page
from repositories.availability import CANCELLED
from repositories.base import page_of
from repositories.groups import ancestor_ids, descendant_ids
from repositories.sessions import FULL


def get_note(session: Session, user_id: int, session_id: int) -> UserSessionNote | None:
    statement = select(UserSessionNote).filter_by(user_id=user_id, session_id=session_id)
    return session.scalars(statement.execution_options(populate_existing=True)).first()


def upsert_note(session: Session, user_id: int, session_id: int, content: str) -> UserSessionNote:
    statement = insert(UserSessionNote).values(user_id=user_id, session_id=session_id, content=content)
    statement = statement.on_conflict_do_update(
        index_elements=[UserSessionNote.user_id, UserSessionNote.session_id],
        set_={"content": content, "updated_at": func.now()},
    ).returning(UserSessionNote)
    return session.scalars(statement, execution_options={"populate_existing": True}).one()


def get_sync(session: Session, user_id: int, provider: str) -> CalendarSync | None:
    statement = select(CalendarSync).filter_by(user_id=user_id, provider=provider).order_by(CalendarSync.id)
    return session.scalars(statement).first()


def get_sync_owner(session: Session, export_token: str) -> tuple[CalendarSync, User] | None:
    statement = (
        select(CalendarSync, User)
        .join(User, User.id == CalendarSync.user_id)
        .where(CalendarSync.export_token == export_token)
    )
    row = session.execute(statement).first()
    return None if row is None else (row[0], row[1])


def calendar_sessions(session: Session, user_id: int) -> Sequence[CourseSession]:
    """Classes the user teaches, or attends through their groups and the groups above them."""
    enrolled = set(session.scalars(select(StudentGroup.group_id).filter_by(user_id=user_id)))
    attended = ancestor_ids(session, enrolled)
    statement = (
        select(CourseSession)
        .options(*FULL)
        .where(
            CourseSession.status != CANCELLED,
            or_(
                CourseSession.id.in_(select(SessionTeacher.session_id).filter_by(teacher_id=user_id)),
                CourseSession.id.in_(select(SessionGroup.session_id).where(SessionGroup.group_id.in_(attended))),
            ),
        )
        .order_by(CourseSession.start_time, CourseSession.id)
    )
    return session.scalars(statement.execution_options(populate_existing=True)).all()


def list_notifications(
    session: Session, user_id: int, unread_only: bool, channel: str | None, page: Page
) -> Sequence[Notification]:
    statement = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        statement = statement.where(Notification.read_at.is_(None))
    if channel is not None:
        statement = statement.where(Notification.channel == channel)
    statement = statement.order_by(Notification.sent_at.desc(), Notification.id.desc())
    return page_of(session, statement.execution_options(populate_existing=True), page)


def active_students(session: Session, group_id: int) -> list[int]:
    """Active students of the group and of its subgroups."""
    statement = (
        select(StudentGroup.user_id)
        .join(User, User.id == StudentGroup.user_id)
        .where(StudentGroup.group_id.in_(descendant_ids(session, [group_id])), User.is_active)
        .distinct()
        .order_by(StudentGroup.user_id)
    )
    return list(session.scalars(statement))


def create_notifications(session: Session, user_ids: Sequence[int], values: dict[str, Any]) -> list[Notification]:
    notifications = [Notification(user_id=user_id, **values) for user_id in user_ids]
    session.add_all(notifications)
    session.flush()
    return notifications


def mark_all_read(session: Session, user_id: int) -> int:
    """Returns the number of notifications that were unread."""
    statement = (
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
        .returning(Notification.id)
    )
    return len(session.scalars(statement).all())
