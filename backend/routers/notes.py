"""Personal note on a class: each user only ever reaches their own."""
from fastapi import APIRouter, status

from db import SessionDep
from dependencies import CurrentUserDep
from errors import found, get_or_404
from models.personal import UserSessionNote
from models.sessions import CourseSession
from repositories import base, personal
from schemas.sessions import NoteIn, NoteOut

router = APIRouter(prefix="/sessions", tags=["personal notes"])

NOTE = "Note personnelle"


@router.get("/{session_id}/notes/me", response_model=NoteOut)
def get_my_note(session_id: int, session: SessionDep, current: CurrentUserDep) -> UserSessionNote:
    get_or_404(session, CourseSession, session_id, "Séance")
    return found(personal.get_note(session, current.id, session_id), NOTE)


@router.put("/{session_id}/notes/me", response_model=NoteOut)
def write_my_note(session_id: int, body: NoteIn, session: SessionDep, current: CurrentUserDep) -> UserSessionNote:
    get_or_404(session, CourseSession, session_id, "Séance")
    note = personal.upsert_note(session, current.id, session_id, body.content)
    session.commit()
    return note


@router.delete("/{session_id}/notes/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_note(session_id: int, session: SessionDep, current: CurrentUserDep) -> None:
    base.delete(session, found(personal.get_note(session, current.id, session_id), NOTE))
    session.commit()
