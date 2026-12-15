"""Student groups and their enrolments."""
from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import STUDENT, CurrentUserDep, StaffDep, TeachingDep
from errors import found, get_or_404, not_found, unprocessable
from models.pedagogy import AcademicYear, Group, Program
from models.users import User
from pagination import PageDep
from repositories import base, groups
from repositories.users import ids_with_role
from schemas.groups import GroupCreate, GroupDetailOut, GroupOut, GroupUpdate, StudentsAddedOut, StudentsIn
from schemas.users import UserSummaryOut

router = APIRouter(prefix="/groups", tags=["groups"])

_REFERENCES = (
    ("program_id", Program, "Filière"),
    ("academic_year_id", AcademicYear, "Année académique"),
    ("parent_group_id", Group, "Groupe parent"),
)


def _check_references(session: Session, values: dict[str, Any], group_id: int | None = None) -> None:
    for name, model, label in _REFERENCES:
        if values.get(name) is not None and base.get(session, model, values[name]) is None:
            raise unprocessable(f"{label} introuvable")
    parent = values.get("parent_group_id")
    if parent is not None and group_id is not None and parent in groups.descendant_ids(session, [group_id]):
        raise unprocessable("parent_group_id créerait un cycle")


def _reload(session: Session, group_id: int) -> Group:
    return found(groups.get_group(session, group_id), "Groupe")


@router.get("", response_model=list[GroupOut])
def list_groups(
    session: SessionDep,
    page: PageDep,
    _: CurrentUserDep,
    filters: Annotated[groups.GroupFilters, Depends()],
) -> Sequence[Group]:
    return groups.list_groups(session, filters, page)


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(body: GroupCreate, session: SessionDep, _: StaffDep) -> Group:
    _check_references(session, body.model_dump())
    group = base.add(session, Group(**body.model_dump()))
    session.commit()
    return _reload(session, group.id)


@router.get("/{group_id}", response_model=GroupDetailOut)
def get_group(group_id: int, session: SessionDep, _: CurrentUserDep) -> GroupDetailOut:
    group = GroupOut.model_validate(_reload(session, group_id))
    children = [GroupOut.model_validate(child) for child in groups.list_children(session, group_id)]
    return GroupDetailOut(**group.model_dump(), children=children)


@router.put("/{group_id}", response_model=GroupOut)
def update_group(group_id: int, body: GroupUpdate, session: SessionDep, _: StaffDep) -> Group:
    group = _reload(session, group_id)
    changes = body.changes()
    _check_references(session, changes, group_id)
    base.update(session, group, changes)
    session.commit()
    return _reload(session, group_id)


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(group_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, _reload(session, group_id))
    session.commit()


@router.get("/{group_id}/students", response_model=list[UserSummaryOut])
def list_students(group_id: int, session: SessionDep, page: PageDep, _: TeachingDep) -> Sequence[User]:
    get_or_404(session, Group, group_id, "Groupe")
    return groups.list_students(session, group_id, page)


@router.post("/{group_id}/students", response_model=StudentsAddedOut, status_code=status.HTTP_201_CREATED)
def add_students(group_id: int, body: StudentsIn, session: SessionDep, _: StaffDep) -> StudentsAddedOut:
    get_or_404(session, Group, group_id, "Groupe")
    ids = list(dict.fromkeys(body.user_ids))
    invalid = set(ids) - ids_with_role(session, ids, STUDENT)
    if invalid:
        raise unprocessable(f"Utilisateurs inexistants ou sans rôle STUDENT : {sorted(invalid)}")
    added = groups.add_students(session, group_id, ids)
    session.commit()
    return StudentsAddedOut(group_id=group_id, added=added)


@router.delete("/{group_id}/students", status_code=status.HTTP_204_NO_CONTENT)
def remove_students(
    group_id: int,
    session: SessionDep,
    _: StaffDep,
    user_id: Annotated[list[int], Query(description="Un ou plusieurs ids : ?user_id=1&user_id=2")],
) -> None:
    get_or_404(session, Group, group_id, "Groupe")
    groups.remove_students(session, group_id, user_id)
    session.commit()


@router.delete("/{group_id}/students/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student(group_id: int, user_id: int, session: SessionDep, _: StaffDep) -> None:
    get_or_404(session, Group, group_id, "Groupe")
    if not groups.remove_students(session, group_id, [user_id]):
        raise not_found("Inscription")
    session.commit()
