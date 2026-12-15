"""Calendar synchronisation: private export link and iCalendar feed."""
import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Response, status

from db import SessionDep
from dependencies import CurrentUserDep
from models.personal import CalendarSync
from models.sessions import CourseSession
from repositories import base, personal
from schemas.personal import CalendarTokenIn, CalendarTokenOut
from services.ics import Event, build_calendar

router = APIRouter(prefix="/calendar", tags=["calendar"])


def _token_out(sync: CalendarSync) -> CalendarTokenOut:
    return CalendarTokenOut(
        id=sync.id,
        user_id=sync.user_id,
        provider=sync.provider,
        export_token=sync.export_token,
        last_sync_at=sync.last_sync_at,
        ics_url=f"/calendar/ics/{sync.export_token}",
    )


def _event(course: CourseSession) -> Event:
    teachers = sorted(f"{t.teacher.first_name} {t.teacher.last_name}" for t in course.teachers)
    group_names = sorted(g.group.name for g in course.groups)
    description = [f"Type : {course.session_type.label}"]
    if teachers:
        description.append(f"Intervenant(s) : {', '.join(teachers)}")
    if group_names:
        description.append(f"Groupe(s) : {', '.join(group_names)}")
    if course.comment:
        description.append(f"Note : {course.comment}")
    place = (course.room.name, course.room.building) if course.room else ()
    return Event(
        uid=f"session-{course.id}@sae-edt",
        start=course.start_time,
        end=course.end_time,
        summary=f"[{course.session_type.code}] {course.subject.code} - {course.subject.title}",
        location=" - ".join(part for part in place if part),
        description=description,
    )


@router.post("/token", response_model=CalendarTokenOut, status_code=status.HTTP_201_CREATED)
def create_or_get_token(
    session: SessionDep, current: CurrentUserDep, body: CalendarTokenIn | None = None
) -> CalendarTokenOut:
    wanted = body or CalendarTokenIn()
    sync = personal.get_sync(session, current.id, wanted.provider)
    if sync is None:
        token = secrets.token_urlsafe(32)
        sync = base.add(session, CalendarSync(user_id=current.id, provider=wanted.provider, export_token=token))
    elif wanted.regenerate:
        base.update(session, sync, {"export_token": secrets.token_urlsafe(32), "last_sync_at": None})
    session.commit()
    return _token_out(sync)


@router.get("/ics/{export_token}", response_class=Response, responses={200: {"content": {"text/calendar": {}}}})
def export_ics(export_token: str, session: SessionDep) -> Response:
    """Public feed: the unguessable token of the URL stands for the authentication, as calendar
    applications cannot send a header."""
    owner = personal.get_sync_owner(session, export_token)
    if owner is None or not owner[1].is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lien de calendrier invalide")
    sync, user = owner
    base.update(session, sync, {"last_sync_at": datetime.now(UTC)})
    events = [_event(course) for course in personal.calendar_sessions(session, user.id)]
    content = build_calendar(f"EDT - {user.first_name} {user.last_name}", events)
    session.commit()
    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'inline; filename="edt.ics"'},
    )
