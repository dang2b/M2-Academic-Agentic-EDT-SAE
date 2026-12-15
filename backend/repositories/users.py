from collections.abc import Collection, Sequence

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, selectinload

from models.users import Role, User, UserRole
from pagination import Page
from repositories.base import page_of

WITH_ROLES = (selectinload(User.roles),)


def get_user(session: Session, user_id: int) -> User | None:
    # populate_existing: the roles may have just been rewritten in this same session
    return session.get(User, user_id, options=WITH_ROLES, populate_existing=True)


def get_user_by_email(session: Session, email: str) -> User | None:
    statement = select(User).where(func.lower(User.email) == email.lower()).order_by(User.id)
    return session.scalars(statement).first()


def list_users(
    session: Session, page: Page, role: str | None, is_active: bool | None, search: str | None
) -> Sequence[User]:
    statement = select(User).options(*WITH_ROLES).order_by(User.last_name, User.first_name, User.id)
    if is_active is not None:
        statement = statement.where(User.is_active == is_active)
    if search:
        columns = (User.last_name, User.first_name, User.email)
        statement = statement.where(or_(*(c.icontains(search, autoescape=True) for c in columns)))
    if role:
        holders = select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.code == role)
        statement = statement.where(User.id.in_(holders))
    return page_of(session, statement.execution_options(populate_existing=True), page)


def roles_by_codes(session: Session, codes: Collection[str]) -> Sequence[Role]:
    return session.scalars(select(Role).where(Role.code.in_(codes))).all()


def set_roles(session: Session, user_id: int, roles: Collection[Role]) -> None:
    """Replaces every role of the user."""
    session.execute(delete(UserRole).where(UserRole.user_id == user_id))
    session.add_all(UserRole(user_id=user_id, role_id=role.id) for role in roles)
    session.flush()


def ids_with_role(session: Session, user_ids: Collection[int], code: str) -> set[int]:
    statement = (
        select(UserRole.user_id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == code, UserRole.user_id.in_(user_ids))
    )
    return set(session.scalars(statement))
