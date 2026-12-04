"""Student groups and their hierarchy (promotion > TD > TP)."""
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from sqlalchemy import CTE, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from models.pedagogy import Group, StudentGroup
from models.users import User
from pagination import Page
from repositories.base import page_of


@dataclass(frozen=True)
class GroupFilters:
    program_id: int | None = None
    academic_year_id: int | None = None
    group_type: str | None = None
    parent_group_id: int | None = None


def get_group(session: Session, group_id: int) -> Group | None:
    # populate_existing: student_count may be stale after an enrolment in this session
    return session.get(Group, group_id, populate_existing=True)


def list_groups(session: Session, filters: GroupFilters, page: Page) -> Sequence[Group]:
    wanted = {name: value for name, value in vars(filters).items() if value is not None}
    statement = select(Group).filter_by(**wanted).order_by(Group.name, Group.id)
    return page_of(session, statement.execution_options(populate_existing=True), page)


def list_children(session: Session, group_id: int) -> Sequence[Group]:
    statement = select(Group).where(Group.parent_group_id == group_id).order_by(Group.name, Group.id)
    return session.scalars(statement.execution_options(populate_existing=True)).all()


def existing_ids(session: Session, group_ids: Collection[int]) -> set[int]:
    return set(session.scalars(select(Group.id).where(Group.id.in_(group_ids))))


def _descendants(group_ids: Collection[int]) -> CTE:
    """The given groups and everything below them."""
    tree = select(Group.id).where(Group.id.in_(group_ids)).cte("descendants", recursive=True)
    child = aliased(Group)
    return tree.union(select(child.id).join(tree, child.parent_group_id == tree.c.id))


def _ancestors(group_ids: Collection[int]) -> CTE:
    """The given groups and everything above them."""
    start = select(Group.id, Group.parent_group_id).where(Group.id.in_(group_ids))
    tree = start.cte("ancestors", recursive=True)
    parent = aliased(Group)
    return tree.union(select(parent.id, parent.parent_group_id).join(tree, parent.id == tree.c.parent_group_id))


def descendant_ids(session: Session, group_ids: Collection[int]) -> set[int]:
    return set(session.scalars(select(_descendants(group_ids).c.id)))


def ancestor_ids(session: Session, group_ids: Collection[int]) -> set[int]:
    return set(session.scalars(select(_ancestors(group_ids).c.id)))


def related_ids(session: Session, group_ids: Collection[int]) -> set[int]:
    """Groups sharing students with the given ones through the hierarchy."""
    return ancestor_ids(session, group_ids) | descendant_ids(session, group_ids)


def count_students(session: Session, group_ids: Collection[int]) -> int:
    """Distinct students of the groups, those enrolled in their subgroups included."""
    members = StudentGroup.group_id.in_(select(_descendants(group_ids).c.id))
    return session.scalar(select(func.count(StudentGroup.user_id.distinct())).where(members))


def list_students(session: Session, group_id: int, page: Page) -> Sequence[User]:
    statement = (
        select(User)
        .join(StudentGroup, StudentGroup.user_id == User.id)
        .where(StudentGroup.group_id == group_id)
        .order_by(User.last_name, User.first_name, User.id)
    )
    return page_of(session, statement, page)


def add_students(session: Session, group_id: int, user_ids: Sequence[int]) -> list[int]:
    """Returns the ids that were not already enrolled."""
    statement = (
        insert(StudentGroup)
        .values([{"user_id": user_id, "group_id": group_id} for user_id in user_ids])
        .on_conflict_do_nothing()
        .returning(StudentGroup.user_id)
    )
    return sorted(session.scalars(statement))


def remove_students(session: Session, group_id: int, user_ids: Collection[int]) -> int:
    """Returns the number of enrolments removed."""
    statement = (
        delete(StudentGroup)
        .where(StudentGroup.group_id == group_id, StudentGroup.user_id.in_(user_ids))
        .returning(StudentGroup.user_id)
    )
    return len(session.scalars(statement).all())
