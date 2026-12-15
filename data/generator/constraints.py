"""Unavailabilities of teachers and rooms, and teacher preferences, drawn at random within the calendar."""
import random
from datetime import timedelta

from generator.calendar import DAY, HALF_DAYS, SEMESTERS, paris_time, teaching_days
from generator.staff import ADJUNCT_SERVICE, Teacher

RESEARCH_SHARE = 0.25  # tenured teachers with a weekly half-day kept for research
CONFERENCE_SHARE = 0.10  # teachers away two days for a conference
ADJUNCT_BUSY_DAYS = 2  # adjuncts have another job: two weekdays off every week
PREFERENCE_SHARE = 0.4
MAINTENANCE_SHARE = 0.05  # rooms closed one week for maintenance


def _all_teaching_days() -> list:
    return [d for sem in SEMESTERS for d in teaching_days(sem["id"])]


def _weekly(user_id: int, weekdays: set[int], hours: tuple, reason: str) -> list[dict]:
    return [{"user_id": user_id, "start_time": paris_time(d, hours[0]), "end_time": paris_time(d, hours[1]),
             "reason": reason} for d in _all_teaching_days() if d.weekday() in weekdays]


def teacher_unavailabilities(rng: random.Random, teachers: list[Teacher]) -> list[dict]:
    rows = []
    days = _all_teaching_days()
    for teacher in teachers:
        if teacher.capacity <= ADJUNCT_SERVICE:
            off = set(rng.sample(range(5), ADJUNCT_BUSY_DAYS))
            rows += _weekly(teacher.id, off, DAY, "Activité professionnelle hors université")
        elif rng.random() < RESEARCH_SHARE:
            rows += _weekly(teacher.id, {rng.randrange(5)}, HALF_DAYS[rng.choice(list(HALF_DAYS))], "Recherche")
        if rng.random() < CONFERENCE_SHARE:
            start = rng.choice(days)
            rows.append({"user_id": teacher.id, "start_time": paris_time(start, DAY[0]),
                         "end_time": paris_time(start + timedelta(days=1), DAY[1]), "reason": "Colloque"})
    return [{"id": i, **row} for i, row in enumerate(rows, start=1)]


def room_unavailabilities(rng: random.Random, rooms: list[dict]) -> list[dict]:
    rows = []
    mondays = [d for d in _all_teaching_days() if d.weekday() == 0]
    for room in rooms:
        if rng.random() < MAINTENANCE_SHARE:
            monday = rng.choice(mondays)
            rows.append({"id": len(rows) + 1, "room_id": room["id"], "start_time": paris_time(monday, DAY[0]),
                         "end_time": paris_time(monday + timedelta(days=4), DAY[1]), "reason": "Maintenance"})
    return rows


def teacher_preferences(rng: random.Random, teachers: list[Teacher]) -> list[dict]:
    rows = []
    for teacher in teachers:
        if rng.random() >= PREFERENCE_SHARE:
            continue
        for _ in range(rng.randint(1, 2)):
            day = rng.choice([None, *range(1, 6)])
            slot = rng.choice(list(HALF_DAYS)) if day is None or rng.random() < 0.5 else None
            rows.append({"id": len(rows) + 1, "teacher_id": teacher.id, "subject_id": "", "day_of_week": day or "",
                         "time_slot": slot or "", "priority": rng.randint(1, 3), "comment": ""})
    return rows
