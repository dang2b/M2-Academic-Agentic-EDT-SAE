from typing import Annotated, ClassVar

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from schemas.common import OutModel, PatchModel, TimeRange

RoomName = Annotated[str, Field(min_length=1, max_length=100)]
Capacity = Annotated[int, Field(ge=0, le=100_000)]
RoomType = Annotated[str, Field(max_length=50)]
Building = Annotated[str, Field(max_length=100)]
Floor = Annotated[str, Field(max_length=20)]
EquipmentLabel = Annotated[str, Field(min_length=1, max_length=100)]
Quantity = Annotated[int, Field(gt=0, le=100_000)]


class RoomCreate(BaseModel):
    name: RoomName
    capacity: Capacity
    room_type: RoomType | None = None
    building: Building | None = None
    floor: Floor | None = None


class RoomUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"room_type", "building", "floor"})
    name: RoomName | None = None
    capacity: Capacity | None = None
    room_type: RoomType | None = None
    building: Building | None = None
    floor: Floor | None = None


class RoomEquipmentOut(OutModel):
    equipment_id: int
    label: str
    quantity: int


class RoomEquipmentLinkOut(RoomEquipmentOut):
    room_id: int


class RoomOut(OutModel):
    id: int
    name: str
    capacity: int
    room_type: str | None
    building: str | None
    floor: str | None
    equipments: list[RoomEquipmentOut]

    @field_validator("equipments")
    @classmethod
    def _by_label(cls, equipments: list[RoomEquipmentOut]) -> list[RoomEquipmentOut]:
        return sorted(equipments, key=lambda equipment: equipment.label)


class EquipmentCreate(BaseModel):
    label: EquipmentLabel


class EquipmentUpdate(PatchModel):
    label: EquipmentLabel | None = None


class EquipmentOut(OutModel):
    id: int
    label: str


class RoomEquipmentAdd(BaseModel):
    equipment_id: int
    quantity: Quantity = 1


class RoomEquipmentUpdate(BaseModel):
    quantity: Quantity


class UnavailabilityCreate(TimeRange):
    reason: str | None = Field(default=None, max_length=255)


class RoomUnavailabilityOut(OutModel):
    id: int
    room_id: int
    start_time: AwareDatetime
    end_time: AwareDatetime
    reason: str | None
