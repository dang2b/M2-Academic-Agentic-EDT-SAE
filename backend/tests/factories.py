"""Test data written straight to the database."""
import itertools
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.pedagogy import AcademicYear, Group, Program, Semester, SessionType, StudentGroup, Subject
from models.rooms import Room
from models.users import Role, User, UserRole
from security import create_token, hash_password

PASSWORD = "correct-horse-battery"
MONDAY_8H = datetime(2026, 10, 5, 8, 0, tzinfo=UTC)
_numbers = itertools.count(1)


@cache
def _password_hash() -> str:
    return hash_password(PASSWORD)  # hashed once: bcrypt is deliberately slow


def save[T](session: Session, entity: T) -> T:
    session.add(entity)
    session.commit()
    return entity


def make_user(session: Session, *roles: str, **values) -> User:
    number = next(_numbers)
    values = {"last_name": f"Nom{number}", "first_name": "Prénom", "email": f"user{number}@example.com"} | values
    user = save(session, User(password_hash=_password_hash(), **values))
    ids = session.scalars(select(Role.id).where(Role.code.in_(roles))).all()
    session.add_all(UserRole(user_id=user.id, role_id=role_id) for role_id in ids)
    session.commit()
    return user


def headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_token(user.id, 'access')}"}


def make_room(session: Session, capacity: int = 30, **values) -> Room:
    return save(session, Room(name=values.pop("name", f"Salle {next(_numbers)}"), capacity=capacity, **values))


def make_group(session: Session, campus: "Campus", students: Iterable[User] = (), **values) -> Group:
    values = {"name": f"Groupe {next(_numbers)}", "group_type": "TD"} | values
    group = save(session, Group(program_id=campus.program.id, academic_year_id=campus.year.id, **values))
    session.add_all(StudentGroup(user_id=student.id, group_id=group.id) for student in students)
    session.commit()
    return group


@dataclass
class Campus:
    year: AcademicYear
    semester: Semester
    program: Program
    subject: Subject
    session_type_id: int


def make_campus(session: Session) -> Campus:
    number = next(_numbers)
    period = {"start_date": date(2026, 9, 1), "end_date": date(2027, 6, 30)}
    year = save(session, AcademicYear(label=f"Année {number}", **period))
    semester = save(session, Semester(label="S1", academic_year_id=year.id, **period))
    program = save(session, Program(name="Informatique", level="M2"))
    subject = save(session, Subject(code="ALGO", title="Algorithmique", program_id=program.id, semester_id=semester.id))
    type_id = session.scalar(select(SessionType.id).where(SessionType.code == "TD"))
    return Campus(year, semester, program, subject, type_id)


def session_body(campus: Campus, start: datetime = MONDAY_8H, minutes: int = 90, **values) -> dict:
    """JSON body of POST /sessions."""
    return {
        "subject_id": campus.subject.id,
        "session_type_id": campus.session_type_id,
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(minutes=minutes)).isoformat(),
    } | values
