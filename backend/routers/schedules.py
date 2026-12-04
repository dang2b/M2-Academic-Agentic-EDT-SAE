"""Timetable generation. The contract is defined and validated; no algorithm is connected yet:
the ones in `scheduling/` need teaching assignments that the database does not store."""
from fastapi import APIRouter, HTTPException, status

from db import SessionDep
from dependencies import StaffDep
from errors import check_period, get_or_404
from models.pedagogy import Program, Semester
from schemas.schedules import GenerateIn, GenerateOut

router = APIRouter(prefix="/schedules", tags=["generation"])


@router.post("/generate", response_model=GenerateOut, responses={501: {"description": "Aucun algorithme branché"}})
def generate_schedule(body: GenerateIn, session: SessionDep, _: StaffDep) -> GenerateOut:
    semester = get_or_404(session, Semester, body.semester_id, "Semestre")
    if body.program_id is not None:
        get_or_404(session, Program, body.program_id, "Filière")
    check_period(body.start_date or semester.start_date, body.end_date or semester.end_date)
    detail = f"Algorithme '{body.algorithm}' pas encore branché sur la base"
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, detail)
