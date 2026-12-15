"""In-app and e-mail notifications. Nothing is sent by e-mail yet: they are only recorded."""
from collections.abc import Sequence
from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import ADMIN, CurrentUserDep, TeachingDep
from errors import get_or_404, not_found, unprocessable
from models.pedagogy import Group
from models.personal import Notification
from models.sessions import CourseSession
from models.users import User
from pagination import PageDep
from repositories import base, personal
from schemas.personal import (
    NotificationChannel,
    NotificationCreate,
    NotificationOut,
    NotificationsCreatedOut,
    ReadAllOut,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])

NOTIFICATION = "Notification"


def _recipients(session: Session, body: NotificationCreate) -> list[int]:
    ids = []
    if body.user_id is not None:
        get_or_404(session, User, body.user_id, "Utilisateur")
        ids.append(body.user_id)
    if body.group_id is not None:
        get_or_404(session, Group, body.group_id, "Groupe")
        ids += personal.active_students(session, body.group_id)
    if not ids:
        raise unprocessable("Aucun destinataire actif trouvé")
    return list(dict.fromkeys(ids))


@router.get("/me", response_model=list[NotificationOut])
def list_my_notifications(
    session: SessionDep,
    page: PageDep,
    current: CurrentUserDep,
    unread_only: bool = False,
    channel: NotificationChannel | None = None,
) -> Sequence[Notification]:
    return personal.list_notifications(session, current.id, unread_only, channel, page)


@router.post("", response_model=NotificationsCreatedOut, status_code=status.HTTP_201_CREATED)
def create_notifications(body: NotificationCreate, session: SessionDep, _: TeachingDep) -> NotificationsCreatedOut:
    if body.session_id is not None:
        get_or_404(session, CourseSession, body.session_id, "Séance")
    values = body.model_dump(exclude={"user_id", "group_id"})
    created = personal.create_notifications(session, _recipients(session, body), values)
    session.commit()
    return NotificationsCreatedOut(
        created_count=len(created), notifications=[NotificationOut.model_validate(n) for n in created]
    )


@router.put("/me/read-all", response_model=ReadAllOut)
def mark_all_read(session: SessionDep, current: CurrentUserDep) -> ReadAllOut:
    updated = personal.mark_all_read(session, current.id)
    session.commit()
    return ReadAllOut(updated_count=updated)


@router.put("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, session: SessionDep, current: CurrentUserDep) -> Notification:
    notification = get_or_404(session, Notification, notification_id, NOTIFICATION)
    if notification.user_id != current.id:
        raise not_found(NOTIFICATION)  # someone else's: its existence is not revealed
    if notification.read_at is None:
        base.update(session, notification, {"read_at": datetime.now(UTC)})
    session.commit()
    return notification


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notification(notification_id: int, session: SessionDep, current: CurrentUserDep) -> None:
    notification = get_or_404(session, Notification, notification_id, NOTIFICATION)
    if notification.user_id != current.id and not current.has_any(ADMIN):
        raise not_found(NOTIFICATION)
    base.delete(session, notification)
    session.commit()
