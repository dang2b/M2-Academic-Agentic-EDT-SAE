"""Fictitious teachers and teaching assignments (teacher, subject, session type, group, planned hours)."""
from collections.abc import Callable
from dataclasses import dataclass, field

from generator.catalogue import Catalogue, Subject
from generator.groups import PromoGroups

EQ_TD = {"CM": 1.5, "TD": 1.0, "TP": 1.0}  # French TD-equivalent weighting of teaching hours
TENURED_SERVICE = 192  # TD-equivalent hours per year of a tenured lecturer
ADJUNCT_SERVICE = 64  # yearly cap of an adjunct (vacataire)
ADJUNCT_EVERY = 4  # one recruit in four is an adjunct
TEACHER_ID_START = 1000


@dataclass
class Teacher:
    id: int
    composante: str
    capacity: float
    load: float = 0.0
    subjects: set[int] = field(default_factory=set)

    def fits(self, hours: float) -> bool:
        return self.load + hours <= self.capacity


@dataclass
class Staff:
    """Teachers recruited per faculty as the teaching load requires."""

    teachers: list[Teacher] = field(default_factory=list)
    pools: dict[str, list[Teacher]] = field(default_factory=dict)

    def pick(self, composante: str, subject_id: int, hours: float) -> Teacher:
        # First fit, preferring a teacher already on the subject: services fill up as in real faculties.
        pool = self.pools.setdefault(composante, [])
        teacher = (
            next((t for t in pool if subject_id in t.subjects and t.fits(hours)), None)
            or next((t for t in pool if t.fits(hours)), None)
            or self._recruit(composante, hours)
        )
        teacher.load += hours
        teacher.subjects.add(subject_id)
        return teacher

    def _recruit(self, composante: str, hours: float) -> Teacher:
        adjunct = (len(self.teachers) + 1) % ADJUNCT_EVERY == 0 and hours <= ADJUNCT_SERVICE
        teacher = Teacher(TEACHER_ID_START + len(self.teachers), composante, ADJUNCT_SERVICE if adjunct else TENURED_SERVICE)
        self.teachers.append(teacher)
        self.pools[composante].append(teacher)
        return teacher


def assign_teachers(
    catalogue: Catalogue,
    groups: dict[int, PromoGroups],
    room_type_of: Callable[[Subject, str], str | None],
) -> tuple[Staff, list[dict]]:
    staff, rows = Staff(), []
    for subject in catalogue.subjects:
        for session_type, hours in subject.hours.items():
            for group in groups[subject.promo.id].targets(subject, session_type):
                teacher = staff.pick(subject.promo.program.composante, subject.id, hours * EQ_TD[session_type])
                rows.append({
                    "id": len(rows) + 1,
                    "teacher_id": teacher.id,
                    "subject_id": subject.id,
                    "session_type_code": session_type,
                    "group_id": group.id,
                    "planned_hours": hours,
                    "room_type": room_type_of(subject, session_type) or "",
                })
    return staff, rows
