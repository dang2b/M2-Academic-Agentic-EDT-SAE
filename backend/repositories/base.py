"""Generic reads and writes shared by the repositories. A repository never commits."""
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import Select
from sqlalchemy.orm import Session

from pagination import Page


def get[T](session: Session, model: type[T], key: object) -> T | None:
    return session.get(model, key)


def add[T](session: Session, entity: T) -> T:
    session.add(entity)
    session.flush()
    return entity


def update[T](session: Session, entity: T, changes: Mapping[str, Any]) -> T:
    for name, value in changes.items():
        setattr(entity, name, value)
    session.flush()
    return entity


def delete(session: Session, entity: object) -> None:
    session.delete(entity)
    session.flush()


def page_of[T](session: Session, statement: Select[tuple[T]], page: Page) -> Sequence[T]:
    return session.scalars(statement.limit(page.limit).offset(page.offset)).unique().all()
