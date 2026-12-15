"""Academic years, semesters, programs, subjects, session types and planned volumes."""
from datetime import date
from decimal import Decimal
from typing import Annotated, ClassVar, Self

from pydantic import BaseModel, Field, model_validator

from schemas.common import OutModel, PatchModel

Label = Annotated[str, Field(min_length=1, max_length=50)]
ProgramName = Annotated[str, Field(min_length=1, max_length=150)]
Level = Annotated[str, Field(max_length=50)]
SubjectCode = Annotated[str, Field(min_length=1, max_length=50)]
SubjectTitle = Annotated[str, Field(min_length=1, max_length=200)]
Hours = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]


class PeriodCreate(BaseModel):
    """An academic year or a semester."""

    label: Label
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end_date <= self.start_date:
            raise ValueError("end_date doit être postérieure à start_date")
        return self


class PeriodUpdate(PatchModel):
    label: Label | None = None
    start_date: date | None = None
    end_date: date | None = None


class YearOut(OutModel):
    id: int
    label: str
    start_date: date
    end_date: date


class SemesterOut(YearOut):
    academic_year_id: int


class ProgramCreate(BaseModel):
    name: ProgramName
    level: Level | None = None


class ProgramUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"level"})
    name: ProgramName | None = None
    level: Level | None = None


class ProgramOut(OutModel):
    id: int
    name: str
    level: str | None


class SubjectCreate(BaseModel):
    code: SubjectCode
    title: SubjectTitle
    semester_id: int


class SubjectUpdate(PatchModel):
    code: SubjectCode | None = None
    title: SubjectTitle | None = None
    semester_id: int | None = None


class SubjectOut(OutModel):
    id: int
    code: str
    title: str
    program_id: int
    semester_id: int


class SessionTypeOut(OutModel):
    id: int
    code: str
    label: str
    bg_color: str
    text_color: str


class VolumeCreate(BaseModel):
    session_type_id: int
    planned_hours: Hours


class VolumeUpdate(BaseModel):
    planned_hours: Hours


class VolumeOut(OutModel):
    id: int
    subject_id: int
    session_type_id: int
    planned_hours: float
    session_type_code: str
    session_type_label: str
