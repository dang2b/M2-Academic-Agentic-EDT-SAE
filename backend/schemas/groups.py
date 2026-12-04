from typing import Annotated, ClassVar

from pydantic import BaseModel, Field

from schemas.common import OutModel, PatchModel

GroupName = Annotated[str, Field(min_length=1, max_length=100)]
GroupType = Annotated[str, Field(min_length=1, max_length=20, description="PROMO, TD, TP…")]


class GroupCreate(BaseModel):
    name: GroupName
    group_type: GroupType
    program_id: int
    academic_year_id: int
    parent_group_id: int | None = None


class GroupUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"parent_group_id"})  # null detaches from the parent
    name: GroupName | None = None
    group_type: GroupType | None = None
    program_id: int | None = None
    academic_year_id: int | None = None
    parent_group_id: int | None = None


class GroupOut(OutModel):
    id: int
    name: str
    group_type: str
    program_id: int
    academic_year_id: int
    parent_group_id: int | None
    student_count: int  # enrolled directly, subgroups excluded


class GroupDetailOut(GroupOut):
    children: list[GroupOut]


class StudentsIn(BaseModel):
    user_ids: list[int] = Field(min_length=1, max_length=500)


class StudentsAddedOut(BaseModel):
    group_id: int
    added: list[int]
