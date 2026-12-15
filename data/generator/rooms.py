"""Rooms sized on the generated teaching load, with their equipment."""
import math
import re
from dataclasses import dataclass

from generator.catalogue import Subject

TEACHING_WEEKS = 12  # per semester, holidays and exams excluded
WEEK_HOURS = 42.5  # 8:30-12:00 and 13:30-18:30, Monday to Friday
OCCUPANCY = 0.6  # share of the week a room can realistically be booked
SALLE_MAX = 48  # above this a class needs a lecture hall
CAPACITY_STEP = {"AMPHI": 20, "SALLE": 6, "TP_INFO": 2, "TP_LABO": 2, "GYMNASE": 10}
TP_ROOM_TYPES = (  # practical classes that need a dedicated room, recognised from the subject title
    ("TP_INFO", re.compile(r"informati|programm|algorithm|donn[ée]es|\bweb\b|logiciel|num[ée]rique|r[ée]seau|"
                           r"syst[eè]mes? d|python|java|multim[ée]dia|\bIA\b|intelligence artificielle|"
                           r"machine learning|\bCAO\b|\bBIM\b|\bSIG\b|d[ée]veloppement|graphi|3D|bureautique|tableur", re.I)),
    # Before the labs: "activités physiques" is sport, not physics.
    ("GYMNASE", re.compile(r"sport|natation|athl[ée]tisme|danse|gymnas|\bAPSA\b|activit[ée]s? physique|"
                           r"\bEPS\b|motricit", re.I)),
    ("TP_LABO", re.compile(r"chimi|biolog|biochim|physique|[ée]colog|microbio|g[ée]n[ée]tique|analyses?\b|"
                           r"g[ée]olog|botaniq|physiolog|mol[ée]culaire|cosm[ée]t|aliment|cellul|[ée]lectroni|"
                           r"[ée]lectrique|thermique|m[ée]canique|instrumentation|anatomie|histolog", re.I)),
)
BUILDINGS = {
    "AMPHI": ("Bâtiment des amphithéâtres", "Amphi"),
    "SALLE": ("Bâtiment d'enseignement", "Salle"),
    "TP_INFO": ("Bâtiment informatique", "Info"),
    "TP_LABO": ("Bâtiment des laboratoires", "Labo"),
    "GYMNASE": ("Halle des sports", "Gymnase"),
}
EQUIPMENTS = ("Vidéoprojecteur", "Tableau blanc", "Sonorisation", "Poste informatique", "Paillasse", "Hotte aspirante",
              "Tapis de sol")


@dataclass
class Demand:
    category: str
    size: int
    hours: float
    semester: int


def tp_room_type(subject: Subject, session_type: str) -> str | None:
    if session_type != "TP":
        return None
    return next((room_type for room_type, pattern in TP_ROOM_TYPES if pattern.search(subject.title)), None)


def category(room_type: str | None, size: int) -> str:
    return room_type or ("AMPHI" if size > SALLE_MAX else "SALLE")


def room_count(demands: list[Demand]) -> int:
    weekly = max(sum(d.hours for d in demands if d.semester % 2 == parity) / TEACHING_WEEKS for parity in (0, 1))
    return max(1, math.ceil(weekly / (WEEK_HOURS * OCCUPANCY)))


def capacities(demands: list[Demand], count: int, step: int) -> list[int]:
    """Room capacities follow the distribution of the group sizes, so that the largest group always fits."""
    sizes = sorted((d.size for d in demands), reverse=True)
    return [math.ceil(sizes[i * len(sizes) // count] / step) * step for i in range(count)]


def build_rooms(demands: list[Demand]) -> list[dict]:
    rooms = []
    for cat in BUILDINGS:
        selected = [d for d in demands if d.category == cat]
        if not selected:
            continue
        building, prefix = BUILDINGS[cat]
        for i, capacity in enumerate(capacities(selected, room_count(selected), CAPACITY_STEP[cat]), start=1):
            rooms.append({
                "id": len(rooms) + 1,
                "name": f"{prefix} {i:02d}",
                "capacity": capacity,
                "room_type": cat,
                "building": building,
                "floor": str(i % 4),
            })
    return rooms


def equipment_rows() -> list[dict]:
    return [{"id": i, "label": label} for i, label in enumerate(EQUIPMENTS, start=1)]


def room_equipment_rows(rooms: list[dict]) -> list[dict]:
    ids = {label: i for i, label in enumerate(EQUIPMENTS, start=1)}
    per_type = {
        "AMPHI": lambda c: {"Vidéoprojecteur": 1, "Sonorisation": 1, "Tableau blanc": 1},
        "SALLE": lambda c: {"Vidéoprojecteur": 1, "Tableau blanc": 1},
        "TP_INFO": lambda c: {"Vidéoprojecteur": 1, "Poste informatique": c},
        "TP_LABO": lambda c: {"Paillasse": max(1, c // 2), "Hotte aspirante": 1, "Tableau blanc": 1},
        "GYMNASE": lambda c: {"Tapis de sol": c, "Sonorisation": 1},
    }
    return [
        {"room_id": room["id"], "equipment_id": ids[label], "quantity": quantity}
        for room in rooms
        for label, quantity in per_type[room["room_type"]](room["capacity"]).items()
    ]
