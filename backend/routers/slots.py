"""Where a class could be moved: used by the front to grey out the slots in conflict."""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query

from config import settings
from db import SessionDep
from dependencies import CurrentUserDep
from errors import get_or_404, unprocessable
from models.sessions import CourseSession
from schemas.sessions import AvailableSlotsOut, DateRangeOut, SlotOut, SlotRoomOut
from services.planning import propose_slots
from services.slots import Calendar

router = APIRouter(prefix="/sessions", tags=["sessions"])

MAX_DAYS = 31


@dataclass
class SlotQuery:
    start_date: Annotated[date | None, Query(description="Défaut : lundi de la semaine de la séance")] = None
    end_date: Annotated[date | None, Query(description="Incluse. Défaut : vendredi de la même semaine")] = None
    day_start_hour: Annotated[int, Query(ge=0, le=22)] = 8
    day_end_hour: Annotated[int, Query(ge=1, le=24)] = 19
    step_minutes: Annotated[int, Query(ge=15, le=240)] = 30
    duration_minutes: Annotated[int | None, Query(ge=15, le=720)] = None
    include_weekends: bool = False


def _calendar(query: SlotQuery, session_day: date) -> Calendar:
    if query.day_end_hour <= query.day_start_hour:
        raise unprocessable("day_end_hour doit être supérieure à day_start_hour")
    first = query.start_date or session_day - timedelta(days=session_day.weekday())
    last = query.end_date or first + timedelta(days=4)
    if last < first:
        raise unprocessable("end_date doit être postérieure ou égale à start_date")
    if (last - first).days > MAX_DAYS:
        raise unprocessable(f"La plage ne peut pas dépasser {MAX_DAYS} jours")
    zone = ZoneInfo(settings.timezone)
    return Calendar(first, last, query.day_start_hour, query.day_end_hour, zone, query.include_weekends)


@router.get("/{session_id}/available-slots", response_model=AvailableSlotsOut)
def available_slots(
    session_id: int, session: SessionDep, _: CurrentUserDep, query: Annotated[SlotQuery, Depends()]
) -> AvailableSlotsOut:
    course = get_or_404(session, CourseSession, session_id, "Séance")
    calendar = _calendar(query, course.start_time.astimezone(ZoneInfo(settings.timezone)).date())
    current_minutes = int((course.end_time - course.start_time).total_seconds() // 60)
    minutes = query.duration_minutes or max(15, current_minutes)
    step = timedelta(minutes=query.step_minutes)
    proposal = propose_slots(session, course, calendar, timedelta(minutes=minutes), step)
    return AvailableSlotsOut(
        session_id=session_id,
        duration_minutes=minutes,
        needed_capacity=proposal.needed_capacity,
        range=DateRangeOut(start_date=calendar.first_day, end_date=calendar.last_day),
        rooms=[SlotRoomOut.model_validate(room) for room in proposal.rooms],
        slots=[SlotOut.model_validate(slot) for slot in proposal.slots],
    )
