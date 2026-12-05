from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.pedagogy import AcademicYear, CalendarPeriod


@pytest.fixture
def year(session: Session) -> AcademicYear:
    year = AcademicYear(label="2026-2027", start_date=date(2026, 9, 1), end_date=date(2027, 8, 31))
    session.add(year)
    session.flush()
    return year


def test_one_day_public_holiday_is_accepted(session: Session, year: AcademicYear) -> None:
    session.add(CalendarPeriod(academic_year_id=year.id, period_type="PUBLIC_HOLIDAY", label="Armistice 1918",
                               start_date=date(2026, 11, 11), end_date=date(2026, 11, 11)))
    session.flush()


@pytest.mark.parametrize(("period_type", "start", "end"), [
    ("BREAK", date(2026, 10, 30), date(2026, 10, 26)),  # ends before it starts
    ("EXAMS", date(2027, 1, 4), date(2027, 1, 15)),  # unknown type
])
def test_invalid_period_is_rejected(session: Session, year: AcademicYear, period_type: str, start: date, end: date) -> None:
    session.add(CalendarPeriod(academic_year_id=year.id, period_type=period_type, label="x", start_date=start, end_date=end))
    with pytest.raises(IntegrityError):
        session.flush()
