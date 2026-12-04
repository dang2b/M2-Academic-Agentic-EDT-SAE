"""Equipment catalogue and the equipment of each room."""
from collections.abc import Sequence

from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import CurrentUserDep, StaffDep
from errors import found, get_or_404
from models.rooms import Equipment, Room, RoomEquipment
from pagination import PageDep
from repositories import base, rooms
from schemas.rooms import (
    EquipmentCreate,
    EquipmentOut,
    EquipmentUpdate,
    RoomEquipmentAdd,
    RoomEquipmentLinkOut,
    RoomEquipmentUpdate,
)

router = APIRouter(tags=["equipment"])


def _link(session: Session, room_id: int, equipment_id: int) -> RoomEquipment:
    return found(rooms.get_link(session, room_id, equipment_id), "Équipement de salle")


@router.get("/equipments", response_model=list[EquipmentOut])
def list_equipments(session: SessionDep, page: PageDep, _: CurrentUserDep) -> Sequence[Equipment]:
    return rooms.list_equipments(session, page)


@router.post("/equipments", response_model=EquipmentOut, status_code=status.HTTP_201_CREATED)
def create_equipment(body: EquipmentCreate, session: SessionDep, _: StaffDep) -> Equipment:
    equipment = base.add(session, Equipment(label=body.label))
    session.commit()
    return equipment


@router.get("/equipments/{equipment_id}", response_model=EquipmentOut)
def get_equipment(equipment_id: int, session: SessionDep, _: CurrentUserDep) -> Equipment:
    return get_or_404(session, Equipment, equipment_id, "Équipement")


@router.put("/equipments/{equipment_id}", response_model=EquipmentOut)
def update_equipment(equipment_id: int, body: EquipmentUpdate, session: SessionDep, _: StaffDep) -> Equipment:
    equipment = base.update(session, get_or_404(session, Equipment, equipment_id, "Équipement"), body.changes())
    session.commit()
    return equipment


@router.delete("/equipments/{equipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_equipment(equipment_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, get_or_404(session, Equipment, equipment_id, "Équipement"))
    session.commit()


@router.get("/rooms/{room_id}/equipments", response_model=list[RoomEquipmentLinkOut])
def list_room_equipments(
    room_id: int, session: SessionDep, page: PageDep, _: CurrentUserDep
) -> Sequence[RoomEquipment]:
    get_or_404(session, Room, room_id, "Salle")
    return rooms.list_links(session, room_id, page)


@router.post("/rooms/{room_id}/equipments", response_model=RoomEquipmentLinkOut, status_code=status.HTTP_201_CREATED)
def add_room_equipment(room_id: int, body: RoomEquipmentAdd, session: SessionDep, _: StaffDep) -> RoomEquipment:
    get_or_404(session, Room, room_id, "Salle")
    get_or_404(session, Equipment, body.equipment_id, "Équipement")
    base.add(session, RoomEquipment(room_id=room_id, **body.model_dump()))
    session.commit()
    return _link(session, room_id, body.equipment_id)


@router.put("/rooms/{room_id}/equipments/{equipment_id}", response_model=RoomEquipmentLinkOut)
def update_room_equipment(
    room_id: int, equipment_id: int, body: RoomEquipmentUpdate, session: SessionDep, _: StaffDep
) -> RoomEquipment:
    base.update(session, _link(session, room_id, equipment_id), body.model_dump())
    session.commit()
    return _link(session, room_id, equipment_id)


@router.delete("/rooms/{room_id}/equipments/{equipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_room_equipment(room_id: int, equipment_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, _link(session, room_id, equipment_id))
    session.commit()
