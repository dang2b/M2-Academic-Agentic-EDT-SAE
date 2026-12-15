"""Scheduled classes, their available slots and the personal notes attached to them."""
from datetime import date
from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from models.sessions import CourseSession
from schemas.common import OutModel, PatchModel, TimeRange
from schemas.rooms import RoomEquipmentOut

SessionStatus = Literal["PLANNED", "CANCELLED"]
Comment = Annotated[str, Field(max_length=5000)]


class SessionTeacherIn(BaseModel):
    teacher_id: int
    is_primary: bool = False


Teachers = Annotated[list[SessionTeacherIn], Field(max_length=50)]
GroupIds = Annotated[list[int], Field(max_length=100)]


class SessionCreate(TimeRange):
    subject_id: int
    session_type_id: int
    room_id: int | None = None
    status: SessionStatus = "PLANNED"
    comment: Comment | None = None
    recurrence_group_id: UUID | None = None
    teachers: Teachers = Field(default_factory=list)
    group_ids: GroupIds = Field(default_factory=list)


class SessionUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"room_id", "comment", "recurrence_group_id"})
    subject_id: int | None = None
    session_type_id: int | None = None
    room_id: int | None = None
    start_time: AwareDatetime | None = None
    end_time: AwareDatetime | None = None
    status: SessionStatus | None = None
    comment: Comment | None = None
    recurrence_group_id: UUID | None = None
    teachers: Teachers | None = None  # replaces the whole list
    group_ids: GroupIds | None = None  # replaces the whole list


class SessionTeacherOut(BaseModel):
    teacher_id: int
    first_name: str
    last_name: str
    email: str
    is_primary: bool


class SessionGroupOut(BaseModel):
    group_id: int
    name: str
    group_type: str
    student_count: int


class SessionOut(BaseModel):
    id: int
    subject_id: int
    subject_code: str
    subject_title: str
    program_id: int
    semester_id: int
    session_type_id: int
    session_type_code: str
    session_type_label: str
    bg_color: str
    text_color: str
    room_id: int | None
    room_name: str | None
    room_capacity: int | None
    room_type: str | None
    room_building: str | None
    room_floor: str | None
    start_time: AwareDatetime
    end_time: AwareDatetime
    status: str
    comment: str | None
    recurrence_group_id: UUID | None
    teachers: list[SessionTeacherOut]
    groups: list[SessionGroupOut]
    total_students: int  # distinct students of the groups, subgroups included


def _teachers_of(course: CourseSession) -> list[SessionTeacherOut]:
    ordered = sorted(course.teachers, key=lambda t: (not t.is_primary, t.teacher.last_name, t.teacher.first_name))
    return [
        SessionTeacherOut(
            teacher_id=link.teacher_id,
            first_name=link.teacher.first_name,
            last_name=link.teacher.last_name,
            email=link.teacher.email,
            is_primary=link.is_primary,
        )
        for link in ordered
    ]


def _groups_of(course: CourseSession) -> list[SessionGroupOut]:
    return [
        SessionGroupOut(
            group_id=link.group_id,
            name=link.group.name,
            group_type=link.group.group_type,
            student_count=link.group.student_count,
        )
        for link in sorted(course.groups, key=lambda g: g.group.name)
    ]


def session_out(course: CourseSession, total_students: int) -> SessionOut:
    """Flattens a class loaded with repositories.sessions.FULL."""
    room, subject, kind = course.room, course.subject, course.session_type
    return SessionOut(
        id=course.id,
        subject_id=course.subject_id,
        subject_code=subject.code,
        subject_title=subject.title,
        program_id=subject.program_id,
        semester_id=subject.semester_id,
        session_type_id=course.session_type_id,
        session_type_code=kind.code,
        session_type_label=kind.label,
        bg_color=kind.bg_color,
        text_color=kind.text_color,
        room_id=course.room_id,
        room_name=room.name if room else None,
        room_capacity=room.capacity if room else None,
        room_type=room.room_type if room else None,
        room_building=room.building if room else None,
        room_floor=room.floor if room else None,
        start_time=course.start_time,
        end_time=course.end_time,
        status=course.status,
        comment=course.comment,
        recurrence_group_id=course.recurrence_group_id,
        teachers=_teachers_of(course),
        groups=_groups_of(course),
        total_students=total_students,
    )


class NoteIn(BaseModel):
    content: str = Field(min_length=1, max_length=10_000)


class NoteOut(OutModel):
    id: int
    user_id: int
    session_id: int
    content: str
    updated_at: AwareDatetime


class SessionDetailOut(SessionOut):
    room_equipments: list[RoomEquipmentOut]
    my_note: NoteOut | None  # visible to its author only


class SlotRoomOut(OutModel):
    id: int
    name: str
    capacity: int
    room_type: str | None


class DateRangeOut(BaseModel):
    start_date: date
    end_date: date


class SlotOut(OutModel):
    start_time: AwareDatetime
    end_time: AwareDatetime
    available: bool
    available_room_ids: list[int]
    conflicts: list[Literal["teacher_conflict", "group_conflict", "no_room_available"]]


class AvailableSlotsOut(BaseModel):
    session_id: int
    duration_minutes: int
    needed_capacity: int
    range: DateRangeOut
    rooms: list[SlotRoomOut]
    slots: list[SlotOut]
