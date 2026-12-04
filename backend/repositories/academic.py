"""Academic years, semesters, programs, subjects, session types and planned volumes."""
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from models.pedagogy import AcademicYear, Program, Semester, SessionType, Subject, SubjectVolume
from pagination import Page
from repositories.base import page_of

WITH_TYPE = (joinedload(SubjectVolume.session_type),)


def list_years(session: Session, page: Page) -> Sequence[AcademicYear]:
    return page_of(session, select(AcademicYear).order_by(AcademicYear.start_date.desc(), AcademicYear.id), page)


def list_semesters(session: Session, year_id: int, page: Page) -> Sequence[Semester]:
    statement = select(Semester).where(Semester.academic_year_id == year_id)
    return page_of(session, statement.order_by(Semester.start_date, Semester.id), page)


def list_programs(session: Session, level: str | None, page: Page) -> Sequence[Program]:
    statement = select(Program).order_by(Program.name, Program.id)
    if level is not None:
        statement = statement.where(Program.level == level)
    return page_of(session, statement, page)


def list_subjects(session: Session, program_id: int, semester_id: int | None, page: Page) -> Sequence[Subject]:
    statement = select(Subject).where(Subject.program_id == program_id).order_by(Subject.code)
    if semester_id is not None:
        statement = statement.where(Subject.semester_id == semester_id)
    return page_of(session, statement, page)


def list_session_types(session: Session, page: Page) -> Sequence[SessionType]:
    return page_of(session, select(SessionType).order_by(SessionType.id), page)


def list_volumes(session: Session, subject_id: int, page: Page) -> Sequence[SubjectVolume]:
    statement = select(SubjectVolume).options(*WITH_TYPE).where(SubjectVolume.subject_id == subject_id)
    return page_of(session, statement.order_by(SubjectVolume.session_type_id), page)


def get_volume(session: Session, volume_id: int) -> SubjectVolume | None:
    return session.get(SubjectVolume, volume_id, options=WITH_TYPE, populate_existing=True)
