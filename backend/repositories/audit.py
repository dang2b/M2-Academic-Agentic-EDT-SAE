from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from models.users import AuditLog
from pagination import Page
from repositories.base import add, page_of

WITH_ACTOR = (joinedload(AuditLog.actor),)


@dataclass(frozen=True)
class AuditFilters:
    actor_user_id: int | None = None
    action: str | None = None
    entity: str | None = None
    entity_id: int | None = None
    start: datetime | None = None
    end: datetime | None = None


def record(
    session: Session,
    actor_id: int,
    action: str,
    entity: str,
    entity_id: int,
    payload: dict[str, Any] | None = None,
) -> None:
    entry = AuditLog(actor_user_id=actor_id, action=action, entity=entity, entity_id=entity_id, payload=payload)
    add(session, entry)


def list_logs(session: Session, page: Page, filters: AuditFilters) -> Sequence[AuditLog]:
    builders = {
        "actor_user_id": lambda v: AuditLog.actor_user_id == v,
        "action": lambda v: func.upper(AuditLog.action) == v.upper(),
        "entity": lambda v: func.lower(AuditLog.entity) == v.lower(),
        "entity_id": lambda v: AuditLog.entity_id == v,
        "start": lambda v: AuditLog.created_at >= v,
        "end": lambda v: AuditLog.created_at <= v,
    }
    conditions = [builders[name](value) for name, value in vars(filters).items() if value is not None]
    statement = select(AuditLog).options(*WITH_ACTOR).where(*conditions)
    return page_of(session, statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()), page)


def get_log(session: Session, log_id: int) -> AuditLog | None:
    return session.get(AuditLog, log_id, options=WITH_ACTOR, populate_existing=True)
