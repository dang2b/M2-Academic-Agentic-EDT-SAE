import csv
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from load_generated import load
from models.pedagogy import AcademicYear, SessionType, Subject, SubjectVolume
from models.users import Role, User, UserRole

FILES = {
    "academic_years": [{"id": 7, "label": "2026-2027", "start_date": "2026-09-01", "end_date": "2027-08-31"}],
    "semesters": [{"id": 3, "label": "S1", "academic_year_id": 7, "start_date": "2026-09-07", "end_date": "2027-01-15"}],
    "programs": [{"id": 5, "name": "Master Informatique", "level": "Master", "composante": "Sciences"}],
    "subjects": [{"id": 11, "code": "P005-S01-01", "title": "Algorithmique", "program_id": 5, "semester_id": 3,
                  "semestre_cursus": 1}],
    "subject_volumes": [{"id": 1, "subject_id": 11, "session_type_code": "TD", "planned_hours": "18.5"}],
    "users": [{"id": 1000, "last_name": "Martin", "first_name": "Lea", "email": "lea.martin.1000@exemple.test",
               "password_hash": "!", "is_active": "true", "created_at": "2026-09-01T00:00:00+02:00"}],
    "user_roles": [{"user_id": 1000, "role_code": "TEACHER"}],
}


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    for name, rows in FILES.items():
        with (tmp_path / f"genere_{name}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return tmp_path


def test_rows_are_loaded_with_codes_resolved(session: Session, directory: Path) -> None:
    counts = load(session.connection(), directory)

    assert counts == {name: 1 for name in FILES}
    assert session.get(Subject, 11).title == "Algorithmique"
    volume = session.get(SubjectVolume, 1)
    assert session.get(SessionType, volume.session_type_id).code == "TD"
    assert str(volume.planned_hours) == "18.50"
    role = session.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id)
                           .where(UserRole.user_id == 1000)).one()
    assert role == "TEACHER"
    assert session.get(User, 1000).created_at.utcoffset() is not None


def test_ids_created_after_the_load_do_not_collide(session: Session, directory: Path) -> None:
    load(session.connection(), directory)
    year = AcademicYear(label="2027-2028", start_date=date(2027, 9, 1), end_date=date(2028, 8, 31))
    session.add(year)
    session.flush()
    assert year.id > 7


def test_a_filled_database_is_left_untouched(session: Session, directory: Path) -> None:
    load(session.connection(), directory)
    with pytest.raises(RuntimeError, match="academic_years"):
        load(session.connection(), directory)
