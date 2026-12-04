"""Programs and their subjects."""
from collections.abc import Sequence

from fastapi import APIRouter, status

from db import SessionDep
from dependencies import CurrentUserDep, StaffDep
from errors import get_or_404
from models.pedagogy import Program, Semester, Subject
from pagination import PageDep
from repositories import academic, base
from schemas.academic import ProgramCreate, ProgramOut, ProgramUpdate, SubjectCreate, SubjectOut, SubjectUpdate

router = APIRouter(tags=["programs and subjects"])


@router.get("/programs", response_model=list[ProgramOut])
def list_programs(session: SessionDep, page: PageDep, _: CurrentUserDep, level: str | None = None) -> Sequence[Program]:
    return academic.list_programs(session, level, page)


@router.post("/programs", response_model=ProgramOut, status_code=status.HTTP_201_CREATED)
def create_program(body: ProgramCreate, session: SessionDep, _: StaffDep) -> Program:
    program = base.add(session, Program(**body.model_dump()))
    session.commit()
    return program


@router.get("/programs/{program_id}", response_model=ProgramOut)
def get_program(program_id: int, session: SessionDep, _: CurrentUserDep) -> Program:
    return get_or_404(session, Program, program_id, "Filière")


@router.put("/programs/{program_id}", response_model=ProgramOut)
def update_program(program_id: int, body: ProgramUpdate, session: SessionDep, _: StaffDep) -> Program:
    program = base.update(session, get_or_404(session, Program, program_id, "Filière"), body.changes())
    session.commit()
    return program


@router.get("/programs/{program_id}/subjects", response_model=list[SubjectOut])
def list_subjects(
    program_id: int, session: SessionDep, page: PageDep, _: CurrentUserDep, semester_id: int | None = None
) -> Sequence[Subject]:
    get_or_404(session, Program, program_id, "Filière")
    return academic.list_subjects(session, program_id, semester_id, page)


@router.post("/programs/{program_id}/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(program_id: int, body: SubjectCreate, session: SessionDep, _: StaffDep) -> Subject:
    get_or_404(session, Program, program_id, "Filière")
    get_or_404(session, Semester, body.semester_id, "Semestre")
    subject = base.add(session, Subject(program_id=program_id, **body.model_dump()))
    session.commit()
    return subject


@router.get("/subjects/{subject_id}", response_model=SubjectOut)
def get_subject(subject_id: int, session: SessionDep, _: CurrentUserDep) -> Subject:
    return get_or_404(session, Subject, subject_id, "Matière")


@router.put("/subjects/{subject_id}", response_model=SubjectOut)
def update_subject(subject_id: int, body: SubjectUpdate, session: SessionDep, _: StaffDep) -> Subject:
    subject = get_or_404(session, Subject, subject_id, "Matière")
    changes = body.changes()
    if "semester_id" in changes:
        get_or_404(session, Semester, changes["semester_id"], "Semestre")
    base.update(session, subject, changes)
    session.commit()
    return subject


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject(subject_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, get_or_404(session, Subject, subject_id, "Matière"))
    session.commit()
