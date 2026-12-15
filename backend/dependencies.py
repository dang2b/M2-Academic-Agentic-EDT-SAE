"""Authentication and role checks injected into routes with Depends."""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from db import SessionDep
from models.users import User
from repositories.users import get_user
from security import TokenError, TokenPayload, decode_token
from services.denylist import TokenDenylist, get_denylist

ADMIN = "ADMIN"
MANAGER = "MANAGER"
TEACHER = "TEACHER"
STUDENT = "STUDENT"
STAFF_ROLES = (ADMIN, MANAGER)  # may edit the pedagogical structure and the timetable

bearer = HTTPBearer(auto_error=False)
DenylistDep = Annotated[TokenDenylist, Depends(get_denylist)]


@dataclass(frozen=True)
class CurrentUser:
    user: User
    roles: frozenset[str]
    token: TokenPayload

    @property
    def id(self) -> int:
        return self.user.id

    def has_any(self, *codes: str) -> bool:
        return not self.roles.isdisjoint(codes)

    @property
    def is_staff(self) -> bool:
        return self.has_any(*STAFF_ROLES)


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


def forbidden() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants")


def get_current_user(
    session: SessionDep,
    revoked: DenylistDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> CurrentUser:
    if credentials is None:
        raise unauthorized("Authentification requise")
    try:
        token = decode_token(credentials.credentials, "access")
    except TokenError as error:
        raise unauthorized("Token invalide ou expiré") from error
    if revoked.is_revoked(token.jti):
        raise unauthorized("Token révoqué")
    user = get_user(session, token.user_id)
    if user is None or not user.is_active:
        raise unauthorized("Utilisateur inconnu ou désactivé")
    return CurrentUser(user=user, roles=frozenset(r.code for r in user.roles), token=token)


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_roles(*codes: str) -> Callable[[CurrentUser], CurrentUser]:
    """Dependency requiring at least one of the given roles."""

    def check(current: CurrentUserDep) -> CurrentUser:
        if not current.has_any(*codes):
            raise forbidden()
        return current

    return check


AdminDep = Annotated[CurrentUser, Depends(require_roles(ADMIN))]
StaffDep = Annotated[CurrentUser, Depends(require_roles(*STAFF_ROLES))]
TeachingDep = Annotated[CurrentUser, Depends(require_roles(*STAFF_ROLES, TEACHER))]
