"""Calendar export, notifications and audit history."""
from typing import Any, Literal, Self

from pydantic import AwareDatetime, BaseModel, Field, model_validator

from schemas.common import OutModel

NotificationChannel = Literal["IN_APP", "EMAIL"]


class CalendarTokenIn(BaseModel):
    provider: str = Field(default="ICS", min_length=1, max_length=50)
    regenerate: bool = False


class CalendarTokenOut(BaseModel):
    id: int
    user_id: int
    provider: str
    export_token: str
    last_sync_at: AwareDatetime | None
    ics_url: str


class NotificationCreate(BaseModel):
    user_id: int | None = Field(default=None, description="Destinataire unique")
    group_id: int | None = Field(default=None, description="Groupe destinataire, sous-groupes inclus")
    session_id: int | None = None
    type: str = Field(default="SESSION_CHANGED", min_length=1, max_length=50)
    channel: NotificationChannel = "IN_APP"
    content: str = Field(min_length=1, max_length=5000)

    @model_validator(mode="after")
    def _has_a_target(self) -> Self:
        if self.user_id is None and self.group_id is None:
            raise ValueError("Renseignez au moins user_id ou group_id")
        return self


class NotificationOut(OutModel):
    id: int
    user_id: int
    session_id: int | None
    type: str
    channel: str
    content: str
    sent_at: AwareDatetime
    read_at: AwareDatetime | None


class NotificationsCreatedOut(BaseModel):
    created_count: int
    notifications: list[NotificationOut]


class ReadAllOut(BaseModel):
    updated_count: int


class AuditLogOut(OutModel):
    id: int
    actor_user_id: int | None
    actor_first_name: str | None
    actor_last_name: str | None
    actor_email: str | None
    action: str
    entity: str
    entity_id: int | None
    payload: dict[str, Any] | None
    created_at: AwareDatetime
