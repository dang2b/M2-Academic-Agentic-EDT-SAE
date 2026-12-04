"""User unavailabilities and teacher preferences."""
from typing import Annotated, ClassVar

from pydantic import AwareDatetime, BaseModel, Field

from schemas.common import OutModel, PatchModel

DayOfWeek = Annotated[int, Field(ge=1, le=7, description="1 = lundi … 7 = dimanche")]
TimeSlot = Annotated[str, Field(max_length=20, description="Ex : MORNING, AFTERNOON")]
Priority = Annotated[int, Field(ge=-32768, le=32767)]
Comment = Annotated[str, Field(max_length=2000)]


class UserUnavailabilityOut(OutModel):
    id: int
    user_id: int
    start_time: AwareDatetime
    end_time: AwareDatetime
    reason: str | None


class PreferenceCreate(BaseModel):
    subject_id: int | None = None
    day_of_week: DayOfWeek | None = None
    time_slot: TimeSlot | None = None
    priority: Priority = 0
    comment: Comment | None = None


class PreferenceUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"subject_id", "day_of_week", "time_slot", "comment"})
    subject_id: int | None = None
    day_of_week: DayOfWeek | None = None
    time_slot: TimeSlot | None = None
    priority: Priority | None = None
    comment: Comment | None = None


class PreferenceOut(OutModel):
    id: int
    teacher_id: int
    subject_id: int | None
    subject_code: str | None
    subject_title: str | None
    day_of_week: int | None
    time_slot: str | None
    priority: int
    comment: str | None
