from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.pedagogy import AcademicYear, Group, Program, Semester, SessionType, Subject
from models.sessions import TeachingAssignment
from models.users import User


@pytest.fixture
def assignment(session: Session) -> TeachingAssignment:
    year = AcademicYear(label="2026-2027", start_date=date(2026, 9, 1), end_date=date(2027, 8, 31))
    program = Program(name="Master Informatique")
    session.add_all([year, program])
    session.flush()
    semester = Semester(label="S1", academic_year_id=year.id, start_date=date(2026, 9, 7), end_date=date(2027, 1, 15))
    teacher = User(last_name="Martin", first_name="Lea", email="lea.martin@exemple.test", password_hash="!")
    group = Group(name="M1 - TD1", group_type="TD", program_id=program.id, academic_year_id=year.id)
    session.add_all([semester, teacher, group])
    session.flush()
    subject = Subject(code="P001-S01-01", title="Algorithmique", program_id=program.id, semester_id=semester.id)
    session.add(subject)
    session.flush()
    td = session.scalars(select(SessionType.id).where(SessionType.code == "TD")).one()
    return TeachingAssignment(teacher_id=teacher.id, subject_id=subject.id, session_type_id=td, group_id=group.id,
                              planned_hours=Decimal("18"), room_type="TP_INFO")


def test_assignment_is_stored(session: Session, assignment: TeachingAssignment) -> None:
    session.add(assignment)
    session.flush()
    assert session.get(TeachingAssignment, assignment.id).planned_hours == Decimal("18.00")


def test_zero_hours_are_rejected(session: Session, assignment: TeachingAssignment) -> None:
    assignment.planned_hours = Decimal("0")
    session.add(assignment)
    with pytest.raises(IntegrityError):
        session.flush()


def test_second_teacher_for_the_same_group_is_rejected(session: Session, assignment: TeachingAssignment) -> None:
    session.add(assignment)
    session.flush()
    session.add(TeachingAssignment(teacher_id=assignment.teacher_id, subject_id=assignment.subject_id,
                                   session_type_id=assignment.session_type_id, group_id=assignment.group_id,
                                   planned_hours=Decimal("6")))
    with pytest.raises(IntegrityError):
        session.flush()
