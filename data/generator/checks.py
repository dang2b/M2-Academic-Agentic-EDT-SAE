"""Checks on the generated data: what can be scheduled at all, and what cannot because of the sources."""
from collections import defaultdict

from generator.calendar import SEMESTERS, teaching_days

MAX_WEEKLY_H = 37.5  # 90-min classes: 2 in the morning and 3 in the afternoon, 5 days a week


def check_rooms(files: dict[str, list[dict]]) -> None:
    """Every assignment must fit in at least one room of the right kind, or no schedule can exist."""
    groups = {g["id"]: g for g in files["genere_groups.csv"]}
    largest: dict[str, int] = {}
    for room in files["genere_rooms.csv"]:
        largest[room["room_type"]] = max(largest.get(room["room_type"], 0), room["capacity"])
    anywhere = max(largest.values())
    for a in files["genere_teaching_assignments.csv"]:
        size = groups[a["group_id"]]["effectif"]
        limit = largest.get(a["room_type"], 0) if a["room_type"] else anywhere
        if size > limit:
            raise ValueError(f"assignment {a['id']}: group of {size} fits in no {a['room_type'] or 'room'}")


def _weeks() -> dict[int, float]:
    """Teaching weeks per semester id, from the number of teaching days."""
    return {sem["id"]: len(teaching_days(sem["id"])) / 5 for sem in SEMESTERS}


def _chain_load(group: dict, groups: dict, own: dict, sem: int) -> float:
    """Hours of a group plus all its ancestors: what its students actually attend."""
    load = 0.0
    while group:
        load += own[(group["id"], sem)]
        group = groups.get(group["parent_group_id"])
    return load


def weekly_load(files: dict[str, list[dict]]) -> list[dict]:
    """Weekly hours of each group and its ancestors, per semester, flagged when above what a week can hold."""
    groups = {g["id"]: g for g in files["genere_groups.csv"]}
    semester_of = {s["id"]: s["semester_id"] for s in files["genere_subjects.csv"]}
    weeks = _weeks()
    own: dict[tuple[int, int], float] = defaultdict(float)
    for a in files["genere_teaching_assignments.csv"]:
        sem = semester_of[a["subject_id"]]
        own[(a["group_id"], sem)] += a["planned_hours"] / weeks[sem]
    parents = {g["parent_group_id"] for g in groups.values() if g["parent_group_id"]}
    rows = []
    for group in groups.values():
        if group["id"] in parents:
            continue  # only leaves: a student's week is their leaf group plus its ancestors
        for sem in weeks:
            load = _chain_load(group, groups, own, sem)
            rows.append({"group_id": group["id"], "group_name": group["name"], "semester_id": sem,
                         "heures_hebdo": round(load, 1), "depasse": "oui" if load > MAX_WEEKLY_H else "non"})
    return rows
