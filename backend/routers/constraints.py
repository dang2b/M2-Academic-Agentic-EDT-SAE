"""Unavailabilities of users and preferences of teachers: each sees their own, staff sees all."""
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import TEACHER, CurrentUser, CurrentUserDep, forbidden
from errors import found, get_or_404, not_found, unprocessable
from models.pedagogy import Subject
from models.sessions import TeacherPreference, UserUnavailability
from models.users import User
from pagination import PageDep
from repositories import base, constraints
from repositories.users import ids_with_role
from schemas.constraints import PreferenceCreate, PreferenceOut, PreferenceUpdate, UserUnavailabilityOut
from schemas.rooms import UnavailabilityCreate

router = APIRouter(tags=["availability and preferences"])


def _require_self_or_staff(current: CurrentUser, user_id: int) -> None:
    if current.id != user_id and not current.is_staff:
        raise forbidden()


def _require_teacher(session: Session, user_id: int) -> None:
    get_or_404(session, User, user_id, "Enseignant")
    if not ids_with_role(session, [user_id], TEACHER):
        raise unprocessable("L'utilisateur cible ne possède pas le rôle TEACHER")


def _hide_from_others(current: CurrentUser, owner_id: int, what: str) -> None:
    """404 for someone else's record, so that its existence is not revealed."""
    if owner_id != current.id and not current.is_staff:
        raise not_found(what)


@router.get("/users/{user_id}/unavailabilities", response_model=list[UserUnavailabilityOut])
def list_unavailabilities(
    user_id: int,
    session: SessionDep,
    page: PageDep,
    current: CurrentUserDep,
    start: Annotated[AwareDatetime | None, Query(description="Début de plage (chevauchement)")] = None,
    end: Annotated[AwareDatetime | None, Query(description="Fin de plage (chevauchement)")] = None,
) -> Sequence[UserUnavailability]:
    _require_self_or_staff(current, user_id)
    get_or_404(session, User, user_id, "Utilisateur")
    return constraints.list_unavailabilities(session, user_id, start, end, page)


@router.post(
    "/users/{user_id}/unavailabilities", response_model=UserUnavailabilityOut, status_code=status.HTTP_201_CREATED
)
def create_unavailability(
    user_id: int, body: UnavailabilityCreate, session: SessionDep, current: CurrentUserDep
) -> UserUnavailability:
    _require_self_or_staff(current, user_id)
    get_or_404(session, User, user_id, "Utilisateur")
    unavailability = base.add(session, UserUnavailability(user_id=user_id, **body.model_dump()))
    session.commit()
    return unavailability


@router.delete("/user-unavailabilities/{unavailability_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_unavailability(unavailability_id: int, session: SessionDep, current: CurrentUserDep) -> None:
    what = "Indisponibilité utilisateur"
    unavailability = get_or_404(session, UserUnavailability, unavailability_id, what)
    _hide_from_others(current, unavailability.user_id, what)
    base.delete(session, unavailability)
    session.commit()


def _preference(session: Session, preference_id: int) -> TeacherPreference:
    return found(constraints.get_preference(session, preference_id), "Préférence enseignant")


def _own_preference(session: Session, current: CurrentUser, preference_id: int) -> TeacherPreference:
    preference = _preference(session, preference_id)
    _hide_from_others(current, preference.teacher_id, "Préférence enseignant")
    return preference


@router.get("/teachers/{teacher_id}/preferences", response_model=list[PreferenceOut])
def list_preferences(
    teacher_id: int, session: SessionDep, page: PageDep, current: CurrentUserDep
) -> Sequence[TeacherPreference]:
    _require_self_or_staff(current, teacher_id)
    _require_teacher(session, teacher_id)
    return constraints.list_preferences(session, teacher_id, page)


@router.post("/teachers/{teacher_id}/preferences", response_model=PreferenceOut, status_code=status.HTTP_201_CREATED)
def create_preference(
    teacher_id: int, body: PreferenceCreate, session: SessionDep, current: CurrentUserDep
) -> TeacherPreference:
    _require_self_or_staff(current, teacher_id)
    _require_teacher(session, teacher_id)
    if body.subject_id is not None:
        get_or_404(session, Subject, body.subject_id, "Matière")
    preference = base.add(session, TeacherPreference(teacher_id=teacher_id, **body.model_dump()))
    session.commit()
    return _preference(session, preference.id)


@router.put("/teacher-preferences/{preference_id}", response_model=PreferenceOut)
def update_preference(
    preference_id: int, body: PreferenceUpdate, session: SessionDep, current: CurrentUserDep
) -> TeacherPreference:
    preference = _own_preference(session, current, preference_id)
    changes = body.changes()
    if changes.get("subject_id") is not None:
        get_or_404(session, Subject, changes["subject_id"], "Matière")
    base.update(session, preference, changes)
    session.commit()
    return _preference(session, preference_id)


@router.delete("/teacher-preferences/{preference_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preference(preference_id: int, session: SessionDep, current: CurrentUserDep) -> None:
    base.delete(session, _own_preference(session, current, preference_id))
    session.commit()
