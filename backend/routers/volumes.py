"""Session types and the hours planned per subject and type."""
from collections.abc import Sequence

from fastapi import APIRouter, status

from db import SessionDep
from dependencies import CurrentUserDep, StaffDep
from errors import found, get_or_404
from models.pedagogy import SessionType, Subject, SubjectVolume
from pagination import PageDep
from repositories import academic, base
from schemas.academic import SessionTypeOut, VolumeCreate, VolumeOut, VolumeUpdate

router = APIRouter(tags=["planned volumes"])


@router.get("/session-types", response_model=list[SessionTypeOut])
def list_session_types(session: SessionDep, page: PageDep, _: CurrentUserDep) -> Sequence[SessionType]:
    return academic.list_session_types(session, page)


@router.get("/subjects/{subject_id}/volumes", response_model=list[VolumeOut])
def list_volumes(subject_id: int, session: SessionDep, page: PageDep, _: CurrentUserDep) -> Sequence[SubjectVolume]:
    get_or_404(session, Subject, subject_id, "Matière")
    return academic.list_volumes(session, subject_id, page)


@router.post("/subjects/{subject_id}/volumes", response_model=VolumeOut, status_code=status.HTTP_201_CREATED)
def create_volume(subject_id: int, body: VolumeCreate, session: SessionDep, _: StaffDep) -> SubjectVolume:
    get_or_404(session, Subject, subject_id, "Matière")
    get_or_404(session, SessionType, body.session_type_id, "Type de séance")
    volume = base.add(session, SubjectVolume(subject_id=subject_id, **body.model_dump()))
    session.commit()
    return found(academic.get_volume(session, volume.id), "Volume horaire")


@router.put("/subject-volumes/{volume_id}", response_model=VolumeOut)
def update_volume(volume_id: int, body: VolumeUpdate, session: SessionDep, _: StaffDep) -> SubjectVolume:
    volume = get_or_404(session, SubjectVolume, volume_id, "Volume horaire")
    base.update(session, volume, body.model_dump())
    session.commit()
    return found(academic.get_volume(session, volume_id), "Volume horaire")


@router.delete("/subject-volumes/{volume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_volume(volume_id: int, session: SessionDep, _: StaffDep) -> None:
    base.delete(session, get_or_404(session, SubjectVolume, volume_id, "Volume horaire"))
    session.commit()
