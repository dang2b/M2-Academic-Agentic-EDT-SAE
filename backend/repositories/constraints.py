"""Unavailabilities declared by users and scheduling preferences of teachers."""
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from models.sessions import TeacherPreference, UserUnavailability
from pagination import Page
from repositories.base import page_of

WITH_SUBJECT = (joinedload(TeacherPreference.subject),)


def list_unavailabilities(
    session: Session, user_id: int, start: datetime | None, end: datetime | None, page: Page
) -> Sequence[UserUnavailability]:
    statement = select(UserUnavailability).where(UserUnavailability.user_id == user_id)
    if start is not None:
        statement = statement.where(UserUnavailability.end_time > start)
    if end is not None:
        statement = statement.where(UserUnavailability.start_time < end)
    return page_of(session, statement.order_by(UserUnavailability.start_time, UserUnavailability.id), page)


def list_preferences(session: Session, teacher_id: int, page: Page) -> Sequence[TeacherPreference]:
    statement = (
        select(TeacherPreference)
        .options(*WITH_SUBJECT)
        .where(TeacherPreference.teacher_id == teacher_id)
        .order_by(TeacherPreference.priority.desc(), TeacherPreference.day_of_week, TeacherPreference.id)
    )
    return page_of(session, statement.execution_options(populate_existing=True), page)


def get_preference(session: Session, preference_id: int) -> TeacherPreference | None:
    return session.get(TeacherPreference, preference_id, options=WITH_SUBJECT, populate_existing=True)
