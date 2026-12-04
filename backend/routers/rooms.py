"""Rooms and their unavailabilities."""
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from db import SessionDep
from dependencies import CurrentUserDep, StaffDep
from errors import found, get_or_404
from models.rooms import Room, RoomUnavailability
from pagination import PageDep
from repositories import base, rooms
from schemas.rooms import RoomCreate, RoomOut, RoomUnavailabilityOut, RoomUpdate, UnavailabilityCreate

router = APIRouter(tags=["rooms"])


def _filters(
    room_type: str | None = None,
    building: str | None = None,
    min_capacity: Annotated[int | None, Query(ge=0)] = None,
    equipment_id: int | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Recherche sur le nom ou le bâtiment")] = None,
) -> rooms.RoomFilters:
    return rooms.RoomFilters(room_type, building, min_capacity, equipment_id, q or None)


def _reload(session: Session, room_id: int) -> Room:
    return found(rooms.get_room(session, room_id), "Salle")


@router.get("/rooms", response_model=list[RoomOut])
def list_rooms(
    session: SessionDep,
    page: PageDep,
    _: CurrentUserDep,
    filters: Annotated[rooms.RoomFilters, Depends(_filters)],
) -> Sequence[Room]:
    return rooms.list_rooms(session, filters, page)


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(body: RoomCreate, session: SessionDep, _: StaffDep) -> Room:
    room = base.add(session, Room(**body.model_dump()))
    session.commit()
    return _reload(session, room.id)


@router.get("/rooms/{room_id}", response_model=RoomOut)
def get_room(room_id: int, session: SessionDep, _: CurrentUserDep) -> Room:
    return _reload(session, room_id)


@router.put("/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: int, body: RoomUpdate, session: SessionDep, _: StaffDep) -> Room:
    base.update(session, get_or_404(session, Room, room_id, "Salle"), body.changes())
    session.commit()
    return _reload(session, room_id)


@router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(room_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, get_or_404(session, Room, room_id, "Salle"))
    session.commit()


@router.get("/rooms/{room_id}/unavailabilities", response_model=list[RoomUnavailabilityOut])
def list_unavailabilities(
    room_id: int,
    session: SessionDep,
    page: PageDep,
    _: CurrentUserDep,
    start: Annotated[AwareDatetime | None, Query(description="Début de plage (chevauchement)")] = None,
    end: Annotated[AwareDatetime | None, Query(description="Fin de plage (chevauchement)")] = None,
) -> Sequence[RoomUnavailability]:
    get_or_404(session, Room, room_id, "Salle")
    return rooms.list_unavailabilities(session, room_id, start, end, page)


@router.post(
    "/rooms/{room_id}/unavailabilities", response_model=RoomUnavailabilityOut, status_code=status.HTTP_201_CREATED
)
def create_unavailability(
    room_id: int, body: UnavailabilityCreate, session: SessionDep, _: StaffDep
) -> RoomUnavailability:
    get_or_404(session, Room, room_id, "Salle")
    unavailability = base.add(session, RoomUnavailability(room_id=room_id, **body.model_dump()))
    session.commit()
    return unavailability


@router.delete("/room-unavailabilities/{unavailability_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_unavailability(unavailability_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, get_or_404(session, RoomUnavailability, unavailability_id, "Indisponibilité de salle"))
    session.commit()
