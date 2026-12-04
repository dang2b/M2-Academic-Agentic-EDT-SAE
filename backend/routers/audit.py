"""History of the changes, for administrators."""
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from db import SessionDep
from dependencies import AdminDep
from errors import found
from models.users import AuditLog
from pagination import PageDep
from repositories import audit
from schemas.personal import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["audit"])


def _filters(
    actor_user_id: int | None = None,
    action: str | None = None,
    entity: str | None = None,
    entity_id: int | None = None,
    start: Annotated[AwareDatetime | None, Query(description="Date minimale (incluse)")] = None,
    end: Annotated[AwareDatetime | None, Query(description="Date maximale (incluse)")] = None,
) -> audit.AuditFilters:
    return audit.AuditFilters(actor_user_id, action, entity, entity_id, start, end)


@router.get("", response_model=list[AuditLogOut])
def list_audit_logs(
    session: SessionDep,
    page: PageDep,
    _: AdminDep,
    filters: Annotated[audit.AuditFilters, Depends(_filters)],
) -> Sequence[AuditLog]:
    return audit.list_logs(session, page, filters)


@router.get("/{log_id}", response_model=AuditLogOut)
def get_audit_log(log_id: int, session: SessionDep, _: AdminDep) -> AuditLog:
    return found(audit.get_log(session, log_id), "Entrée d'audit")
