from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import ADMIN, AdminDep, CurrentUserDep
from errors import bad_request, found, get_or_404, unprocessable
from models.users import User
from pagination import PageDep
from repositories import base, users
from schemas.users import RolesIn, UserCreate, UserOut, UserUpdate
from security import hash_password

router = APIRouter(prefix="/users", tags=["users"])


def _set_roles(session: Session, user_id: int, codes: list[str]) -> None:
    wanted = set(codes)
    roles = users.roles_by_codes(session, wanted)
    unknown = wanted - {role.code for role in roles}
    if unknown:
        raise unprocessable(f"Rôles inconnus : {sorted(unknown)}")
    users.set_roles(session, user_id, roles)


def _reload(session: Session, user_id: int) -> User:
    return found(users.get_user(session, user_id), "Utilisateur")


@router.get("/me", response_model=UserOut)
def me(current: CurrentUserDep) -> User:
    return current.user


@router.get("", response_model=list[UserOut])
def list_users(
    session: SessionDep,
    page: PageDep,
    _: AdminDep,
    role: str | None = None,
    is_active: bool | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Recherche sur nom, prénom, e-mail")] = None,
) -> Sequence[User]:
    return users.list_users(session, page, role, is_active, q)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, session: SessionDep, _: AdminDep) -> User:
    user = User(
        last_name=body.last_name,
        first_name=body.first_name,
        email=body.email,
        password_hash=hash_password(body.password),
        is_active=body.is_active,
    )
    base.add(session, user)
    _set_roles(session, user.id, body.roles)
    session.commit()
    return _reload(session, user.id)


@router.put("/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, session: SessionDep, current: AdminDep) -> User:
    changes = body.changes()
    if "password" in changes:
        changes["password_hash"] = hash_password(changes.pop("password"))
    if changes.get("is_active") is False and user_id == current.id:
        raise bad_request("Vous ne pouvez pas désactiver votre propre compte")
    base.update(session, get_or_404(session, User, user_id, "Utilisateur"), changes)
    session.commit()
    return _reload(session, user_id)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, session: SessionDep, current: AdminDep) -> None:
    if user_id == current.id:
        raise bad_request("Vous ne pouvez pas supprimer votre propre compte")
    base.delete(session, get_or_404(session, User, user_id, "Utilisateur"))
    session.commit()


@router.put("/{user_id}/roles", response_model=UserOut)
def set_user_roles(user_id: int, body: RolesIn, session: SessionDep, current: AdminDep) -> User:
    if user_id == current.id and ADMIN not in body.roles:
        raise bad_request("Vous ne pouvez pas retirer votre propre rôle ADMIN")
    get_or_404(session, User, user_id, "Utilisateur")
    _set_roles(session, user_id, body.roles)
    session.commit()
    return _reload(session, user_id)
