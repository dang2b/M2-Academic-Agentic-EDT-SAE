"""Academic years and their semesters."""
from collections.abc import Sequence
from datetime import date

from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import CurrentUserDep, StaffDep
from errors import check_period, get_or_404, unprocessable
from models.pedagogy import AcademicYear, Semester
from pagination import PageDep
from repositories import academic, base
from schemas.academic import PeriodCreate, PeriodUpdate, SemesterOut, YearOut

router = APIRouter(tags=["academic years"])


def _check_within_year(session: Session, year_id: int, start: date, end: date) -> None:
    year = get_or_404(session, AcademicYear, year_id, "Année académique")
    if start < year.start_date or end > year.end_date:
        raise unprocessable("Le semestre doit être inclus dans l'année académique")


@router.get("/academic-years", response_model=list[YearOut])
def list_years(session: SessionDep, page: PageDep, _: CurrentUserDep) -> Sequence[AcademicYear]:
    return academic.list_years(session, page)


@router.post("/academic-years", response_model=YearOut, status_code=status.HTTP_201_CREATED)
def create_year(body: PeriodCreate, session: SessionDep, _: StaffDep) -> AcademicYear:
    year = base.add(session, AcademicYear(**body.model_dump()))
    session.commit()
    return year


@router.get("/academic-years/{year_id}", response_model=YearOut)
def get_year(year_id: int, session: SessionDep, _: CurrentUserDep) -> AcademicYear:
    return get_or_404(session, AcademicYear, year_id, "Année académique")


@router.put("/academic-years/{year_id}", response_model=YearOut)
def update_year(year_id: int, body: PeriodUpdate, session: SessionDep, _: StaffDep) -> AcademicYear:
    year = get_or_404(session, AcademicYear, year_id, "Année académique")
    changes = body.changes()
    check_period(changes.get("start_date", year.start_date), changes.get("end_date", year.end_date))
    base.update(session, year, changes)
    session.commit()
    return year


@router.get("/academic-years/{year_id}/semesters", response_model=list[SemesterOut])
def list_semesters(year_id: int, session: SessionDep, page: PageDep, _: CurrentUserDep) -> Sequence[Semester]:
    get_or_404(session, AcademicYear, year_id, "Année académique")
    return academic.list_semesters(session, year_id, page)


@router.post("/academic-years/{year_id}/semesters", response_model=SemesterOut, status_code=status.HTTP_201_CREATED)
def create_semester(year_id: int, body: PeriodCreate, session: SessionDep, _: StaffDep) -> Semester:
    _check_within_year(session, year_id, body.start_date, body.end_date)
    semester = base.add(session, Semester(academic_year_id=year_id, **body.model_dump()))
    session.commit()
    return semester


@router.put("/semesters/{semester_id}", response_model=SemesterOut)
def update_semester(semester_id: int, body: PeriodUpdate, session: SessionDep, _: StaffDep) -> Semester:
    semester = get_or_404(session, Semester, semester_id, "Semestre")
    changes = body.changes()
    start = changes.get("start_date", semester.start_date)
    end = changes.get("end_date", semester.end_date)
    check_period(start, end)
    _check_within_year(session, semester.academic_year_id, start, end)
    base.update(session, semester, changes)
    session.commit()
    return semester


@router.delete("/semesters/{semester_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_semester(semester_id: int, session: SessionDep, _: StaffDep) -> None:
    # 409 from the global handler while subjects still belong to the semester
    base.delete(session, get_or_404(session, Semester, semester_id, "Semestre"))
    session.commit()
