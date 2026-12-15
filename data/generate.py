"""Generate the genere_*.csv files: the real teaching plans of data/ plus synthetic data for everything else.

Run from the repository root: python data/generate.py
Same seed, same files. See data/README.md for the generation rules.
"""
import random

from generator.calendar import ACADEMIC_YEAR, SEMESTERS, calendar_period_rows
from generator.catalogue import load_catalogue
from generator.checks import check_rooms, weekly_load
from generator.constraints import room_unavailabilities, teacher_preferences, teacher_unavailabilities
from generator.groups import build_groups, build_students
from generator.names import person
from generator.rooms import Demand, build_rooms, category, equipment_rows, room_equipment_rows, tp_room_type
from generator.sizes import assign_sizes
from generator.sources import write_csv
from generator.staff import assign_teachers

SEED = 2026
TEACHER_DOMAIN = "exemple.test"


def catalogue_rows(catalogue) -> dict[str, list[dict]]:
    return {
        "genere_academic_years.csv": [{k: ACADEMIC_YEAR[k] for k in ("id", "label", "start_date", "end_date")}],
        "genere_semesters.csv": [{"id": s["id"], "label": s["label"], "academic_year_id": ACADEMIC_YEAR["id"],
                                  "start_date": s["start"], "end_date": s["end"]} for s in SEMESTERS],
        "genere_calendar_periods.csv": calendar_period_rows(),
        "genere_programs.csv": [{"id": p.id, "name": p.name[:150], "level": p.level, "composante": p.composante}
                                for p in catalogue.programs],
        "genere_subjects.csv": [{"id": s.id, "code": s.code, "title": s.title, "program_id": s.promo.program.id,
                                 "semester_id": 2 - s.semester % 2, "semestre_cursus": s.semester}
                                for s in catalogue.subjects],
        "genere_subject_volumes.csv": [
            {"id": i, "subject_id": s.id, "session_type_code": t, "planned_hours": h}
            for i, (s, t, h) in enumerate(((s, t, h) for s in catalogue.subjects for t, h in s.hours.items()), start=1)
        ],
    }


def group_rows(groups) -> list[dict]:
    return [
        {"id": g.id, "name": g.name, "group_type": g.group_type, "program_id": g.promo.program.id,
         "academic_year_id": ACADEMIC_YEAR["id"], "parent_group_id": g.parent.id if g.parent else "", "effectif": g.size}
        for pg in groups.values() for g in pg.all()
    ]


def room_demands(assignments, groups_by_id, subjects_by_id) -> list[Demand]:
    return [
        Demand(category(a["room_type"] or None, groups_by_id[a["group_id"]]["effectif"]),
               groups_by_id[a["group_id"]]["effectif"], a["planned_hours"], subjects_by_id[a["subject_id"]].semester)
        for a in assignments
    ]


def main() -> None:
    rng = random.Random(SEED)
    catalogue = load_catalogue()
    assign_sizes(catalogue.promos)
    groups = build_groups(catalogue)
    staff, assignments = assign_teachers(catalogue, groups, tp_room_type)
    students, memberships = build_students(rng, groups)
    teachers = [person(rng, t.id, TEACHER_DOMAIN) for t in staff.teachers]
    files = catalogue_rows(catalogue)
    files["genere_groups.csv"] = group_rows(groups)
    groups_by_id = {g["id"]: g for g in files["genere_groups.csv"]}
    rooms = build_rooms(room_demands(assignments, groups_by_id, {s.id: s for s in catalogue.subjects}))
    files |= {
        "genere_users.csv": teachers + students,
        "genere_user_roles.csv": [{"user_id": t["id"], "role_code": "TEACHER"} for t in teachers]
        + [{"user_id": s["id"], "role_code": "STUDENT"} for s in students],
        "genere_student_groups.csv": memberships,
        "genere_teaching_assignments.csv": assignments,
        "genere_rooms.csv": rooms,
        "genere_equipments.csv": equipment_rows(),
        "genere_room_equipments.csv": room_equipment_rows(rooms),
        "genere_room_unavailabilities.csv": room_unavailabilities(rng, rooms),
        "genere_user_unavailabilities.csv": teacher_unavailabilities(rng, staff.teachers),
        "genere_teacher_preferences.csv": teacher_preferences(rng, staff.teachers),
    }
    check_rooms(files)
    files["genere_controle_charge.csv"] = weekly_load(files)
    for name, rows in files.items():
        write_csv(name, rows)
        print(f"{name:40} {len(rows):>7}")


if __name__ == "__main__":
    main()
