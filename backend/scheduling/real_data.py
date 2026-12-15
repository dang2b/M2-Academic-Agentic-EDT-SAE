"""Build one-week `Problem`s from the generated university data (`data/genere_*.csv`).

Pure Python, no database: the benchmark reads the same CSV files the generator wrote.

Hypotheses (the real timetable of a semester does not exist, so a week has to be derived):
- an assignment of H hours is split into round(H / 1.5) sessions of 90 min (one 60 min session
  when H < 1.5), spread over the teaching weeks of the semester with a cumulative rounding whose
  phase depends on the assignment id, so rounding errors do not pile up on the same weeks;
  Bias: round() makes 2 h to 2.25 h one session (up to 25 % of the hours lost) and 11 h gives 7 sessions;
- ordinary sessions (no room type requested) may use any room, specialised rooms included, which
  makes the problem slightly easier than a timetable that reserves them;
- semester 1 only (the first row of semesters.csv); public holidays are not turned into unavailabilities,
  so the reference week must be a holiday-free one (week 7 is);
- a teaching week is a Monday-Friday week not fully covered by a BREAK period;
- teacher and room unavailabilities are the dated ones of the chosen week, clipped to the grid;
- a teacher preference "day, MORNING/AFTERNOON" weighs its `priority` (1 to 3, the meaning of
  the direction is not documented: higher is read as more important).

Usage, from backend/:
    python -m scheduling.real_data --list                     # scopes and their size for the reference week
    python -m scheduling.real_data --export                   # write the 3 reference instances as JSON
"""
import argparse
import csv
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

from scheduling.io import INSTANCES_DIR, save_instance
from scheduling.model import (
    Group,
    HalfDay,
    Preference,
    Problem,
    Room,
    SessionRequest,
    TimeGrid,
    Unavailability,
)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
SESSION_MIN = 90
SHORT_SESSION_MIN = 60
REFERENCE_WEEK = 7  # 0-based index among the teaching weeks of the first semester
PHASE = 0.6180339887  # golden ratio: spreads the phase of consecutive assignment ids

# Named scopes: (label, filter on programs). "small" is one promotion family, "large" is everything.
SCOPES = {
    "real_small": {"program_name": "MASTER MENTION INFORMATIQUE"},
    "real_medium": {"composante": "Faculté des Sciences, Techniques et Santé"},
    "real_large": {},
}


def _read(name: str, data_dir: Path) -> list[dict]:
    with (data_dir / f"genere_{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def teaching_weeks(semester: dict, periods: list[dict]) -> list[date]:
    """Mondays of the semester weeks that are not entirely inside a BREAK period."""
    monday = date.fromisoformat(semester["start_date"])
    monday -= timedelta(days=monday.weekday())
    end = date.fromisoformat(semester["end_date"])
    breaks = [(date.fromisoformat(p["start_date"]), date.fromisoformat(p["end_date"])) for p in periods
              if p["period_type"] == "BREAK"]  # fmt: skip
    weeks = []
    while monday <= end:
        days = [monday + timedelta(days=i) for i in range(5)]
        if not all(any(a <= d <= b for a, b in breaks) for d in days):
            weeks.append(monday)
        monday += timedelta(days=7)
    return weeks


def sessions_in_week(hours: float, week_index: int, n_weeks: int, assignment_id: int) -> int:
    """Number of sessions of an assignment in a week, exact over the semester (cumulative rounding)."""
    total = max(1, round(hours / (SESSION_MIN / 60)))
    phase = (assignment_id * PHASE) % 1
    return math.floor((week_index + 1) * total / n_weeks + phase) - math.floor(week_index * total / n_weeks + phase)


def _local(value: str) -> datetime:
    """Wall-clock time in Paris, naive: the grid is in local time whatever offset the CSV carries."""
    moment = datetime.fromisoformat(value)
    return moment.astimezone(ZoneInfo("Europe/Paris")).replace(tzinfo=None) if moment.tzinfo else moment


def _clip(start: str, end: str, monday: date, grid: TimeGrid) -> list[tuple[int, int, int]]:
    """(day, start_min, end_min) pieces of an interval that fall in the week, within the grid hours."""
    first, last = _local(start), _local(end)
    first_min, last_min = grid.blocks[0][0], grid.blocks[-1][1]
    pieces = []
    for day in range(grid.days):
        d = monday + timedelta(days=day)
        lo = max(first, datetime.combine(d, datetime.min.time()))
        hi = min(last, datetime.combine(d, datetime.max.time()))
        if lo >= hi:
            continue
        s, e = max(lo.hour * 60 + lo.minute, first_min), min(hi.hour * 60 + hi.minute, last_min)
        if s < e:
            pieces.append((day, s, e))
    return pieces


def _scope_groups(data_dir: Path, scope: dict) -> set[int]:
    """Ids of the groups whose program is in the scope."""
    programs = _read("programs", data_dir)
    if "composante" in scope:
        programs = [p for p in programs if p["composante"] == scope["composante"]]
    if "program_name" in scope:
        programs = [p for p in programs if p["name"].upper().startswith(scope["program_name"])]
    ids = {p["id"] for p in programs}
    return {int(g["id"]) for g in _read("groups", data_dir) if g["program_id"] in ids}


def _assignment_sessions(a: dict, week_index: int, n_weeks: int, first_id: int) -> list[SessionRequest]:
    hours = float(a["planned_hours"])
    duration = SESSION_MIN if hours >= SESSION_MIN / 60 else SHORT_SESSION_MIN
    count = sessions_in_week(hours, week_index, n_weeks, int(a["id"]))
    return [
        SessionRequest(
            id=first_id + i, duration_min=duration, teacher_ids=frozenset({int(a["teacher_id"])}),
            group_ids=frozenset({int(a["group_id"])}), session_type=a["session_type_code"],
            subject_id=int(a["subject_id"]), room_type=a["room_type"] or None,
        )
        for i in range(count)
    ]  # fmt: skip


def _build_sessions(in_scope: set[int], semester: dict, week_index: int, n_weeks: int, data_dir: Path):
    """Sessions of the week for the assignments of the semester whose group is in scope."""
    subjects = {s["id"] for s in _read("subjects", data_dir) if s["semester_id"] == semester["id"]}
    sessions: list[SessionRequest] = []
    used_groups: set[int] = set()
    for a in _read("teaching_assignments", data_dir):
        if int(a["group_id"]) in in_scope and a["subject_id"] in subjects:
            sessions += _assignment_sessions(a, week_index, n_weeks, len(sessions) + 1)
            used_groups.add(int(a["group_id"]))
    return sessions, used_groups


def _build_rooms(data_dir: Path) -> tuple[Room, ...]:
    """An ordinary room ("SALLE") has no type; specialised rooms keep theirs (see the module docstring)."""
    return tuple(
        Room(int(r["id"]), int(r["capacity"]), None if r["room_type"] == "SALLE" else r["room_type"], r["name"])
        for r in _read("rooms", data_dir)
    )  # fmt: skip


def build_problem(scope: dict, week_index: int = REFERENCE_WEEK, data_dir: Path = DATA_DIR) -> Problem:
    semester = _read("semesters", data_dir)[0]
    weeks = teaching_weeks(semester, _read("calendar_periods", data_dir))
    monday = weeks[week_index]
    grid = TimeGrid()
    all_groups = {int(g["id"]): g for g in _read("groups", data_dir)}
    in_scope = _scope_groups(data_dir, scope) if scope else set(all_groups)
    sessions, used_groups = _build_sessions(in_scope, semester, week_index, len(weeks), data_dir)
    teachers = {t for s in sessions for t in s.teacher_ids}
    rooms = _build_rooms(data_dir)
    return Problem(
        week=week_index + 1, grid=grid, rooms=rooms, groups=_groups_with_ancestors(used_groups, all_groups),
        sessions=tuple(sessions),
        teacher_unavailabilities=_unavailabilities("user_unavailabilities", "user_id", teachers, monday, grid, data_dir),
        room_unavailabilities=_unavailabilities("room_unavailabilities", "room_id", {r.id for r in rooms}, monday, grid, data_dir),
        preferences=_preferences(teachers, data_dir),
    )  # fmt: skip


def _groups_with_ancestors(used: set[int], all_groups: dict[int, dict]) -> tuple[Group, ...]:
    needed = set(used)
    for gid in used:
        parent = all_groups[gid]["parent_group_id"]
        while parent:
            needed.add(int(parent))
            parent = all_groups[int(parent)]["parent_group_id"]
    return tuple(
        Group(gid, int(all_groups[gid]["effectif"]), int(p) if (p := all_groups[gid]["parent_group_id"]) else None,
              all_groups[gid]["name"])
        for gid in sorted(needed)
    )  # fmt: skip


def _unavailabilities(name: str, key: str, ids: set[int], monday: date, grid: TimeGrid, data_dir: Path):
    found = []
    for row in _read(name, data_dir):
        if int(row[key]) in ids:
            found += [Unavailability(int(row[key]), d, s, e)
                      for d, s, e in _clip(row["start_time"], row["end_time"], monday, grid)]  # fmt: skip
    return tuple(found)


def _preferences(teachers: set[int], data_dir: Path) -> tuple[Preference, ...]:
    prefs = []
    for row in _read("teacher_preferences", data_dir):
        if int(row["teacher_id"]) not in teachers:
            continue
        day = int(row["day_of_week"]) - 1 if row["day_of_week"] else None
        half: HalfDay | None = row["time_slot"] or None  # type: ignore[assignment]
        prefs.append(Preference(int(row["teacher_id"]), day, half, int(row["priority"] or 1)))
    return tuple(prefs)


def describe(problem: Problem) -> dict:
    """Size of an instance and how many sessions can never be placed whatever the algorithm."""
    by_type: dict[str, int] = defaultdict(int)
    for s in problem.sessions:
        by_type[s.session_type] += 1
    impossible = sum(
        not any(r.capacity >= problem.session_size(s) and (s.room_type is None or r.room_type == s.room_type)
                for r in problem.rooms)
        for s in problem.sessions
    )  # fmt: skip
    return {"sessions": len(problem.sessions), "groups": len(problem.groups), "by_type": dict(by_type),
            "no_room_fits": impossible}  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="print the size of each scope")
    parser.add_argument("--export", action="store_true", help="write the scopes as JSON in scheduling/instances/")
    parser.add_argument("--week", type=int, default=REFERENCE_WEEK, help="0-based teaching week")
    args = parser.parse_args(argv)
    for name, scope in SCOPES.items():
        problem = build_problem(scope, args.week)
        print(name, describe(problem), "week of", teaching_weeks(_read("semesters", DATA_DIR)[0],
              _read("calendar_periods", DATA_DIR))[args.week])  # fmt: skip
        if args.export:
            save_instance(problem, INSTANCES_DIR / f"{name}.json")


if __name__ == "__main__":
    main()
