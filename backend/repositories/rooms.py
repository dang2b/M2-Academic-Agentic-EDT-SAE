"""Rooms, the equipment catalogue, room equipment and room unavailabilities."""
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from models.rooms import Equipment, Room, RoomEquipment, RoomUnavailability
from pagination import Page
from repositories.base import page_of

WITH_EQUIPMENT = (selectinload(Room.equipments).joinedload(RoomEquipment.equipment),)
WITH_LABEL = (joinedload(RoomEquipment.equipment),)


@dataclass(frozen=True)
class RoomFilters:
    room_type: str | None = None
    building: str | None = None
    min_capacity: int | None = None
    equipment_id: int | None = None
    search: str | None = None


def _search(value: str):
    return or_(Room.name.icontains(value, autoescape=True), Room.building.icontains(value, autoescape=True))


def get_room(session: Session, room_id: int) -> Room | None:
    return session.get(Room, room_id, options=WITH_EQUIPMENT, populate_existing=True)


def list_rooms(session: Session, filters: RoomFilters, page: Page) -> Sequence[Room]:
    builders = {
        "room_type": lambda v: Room.room_type == v,
        "building": lambda v: Room.building == v,
        "min_capacity": lambda v: Room.capacity >= v,
        "equipment_id": lambda v: Room.id.in_(select(RoomEquipment.room_id).filter_by(equipment_id=v)),
        "search": _search,
    }
    conditions = [builders[name](value) for name, value in vars(filters).items() if value is not None]
    statement = select(Room).options(*WITH_EQUIPMENT).where(*conditions).order_by(Room.name)
    return page_of(session, statement.execution_options(populate_existing=True), page)


def rooms_with_capacity(session: Session, capacity: int) -> Sequence[Room]:
    return session.scalars(select(Room).where(Room.capacity >= capacity).order_by(Room.capacity, Room.name)).all()


def list_equipments(session: Session, page: Page) -> Sequence[Equipment]:
    return page_of(session, select(Equipment).order_by(Equipment.label), page)


def get_link(session: Session, room_id: int, equipment_id: int) -> RoomEquipment | None:
    return session.get(RoomEquipment, (room_id, equipment_id), options=WITH_LABEL, populate_existing=True)


def _links_of(room_id: int) -> Select[tuple[RoomEquipment]]:
    return (
        select(RoomEquipment)
        .join(Equipment, Equipment.id == RoomEquipment.equipment_id)
        .options(*WITH_LABEL)
        .where(RoomEquipment.room_id == room_id)
        .order_by(Equipment.label)
        .execution_options(populate_existing=True)
    )


def list_links(session: Session, room_id: int, page: Page) -> Sequence[RoomEquipment]:
    return page_of(session, _links_of(room_id), page)


def all_links(session: Session, room_id: int) -> Sequence[RoomEquipment]:
    return session.scalars(_links_of(room_id)).all()


def list_unavailabilities(
    session: Session, room_id: int, start: datetime | None, end: datetime | None, page: Page
) -> Sequence[RoomUnavailability]:
    statement = select(RoomUnavailability).where(RoomUnavailability.room_id == room_id)
    if start is not None:
        statement = statement.where(RoomUnavailability.end_time > start)
    if end is not None:
        statement = statement.where(RoomUnavailability.start_time < end)
    return page_of(session, statement.order_by(RoomUnavailability.start_time, RoomUnavailability.id), page)
