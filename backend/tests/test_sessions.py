from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.rooms import RoomUnavailability
from models.sessions import UserUnavailability
from models.users import AuditLog
from tests.factories import MONDAY_8H, Campus, headers, make_group, make_room, make_user, save, session_body


def _conflict_types(response) -> set[str]:
    assert response.status_code == 409, response.text
    return {conflict["type"] for conflict in response.json()["detail"]["conflicts"]}


def test_create_read_and_audit_a_class(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    room, teacher = make_room(session), make_user(session, "TEACHER")
    group = make_group(session, campus, students=[make_user(session, "STUDENT")])
    body = session_body(campus, room_id=room.id, group_ids=[group.id], teachers=[{"teacher_id": teacher.id}])

    created = client.post("/sessions", json=body, headers=admin)
    course = created.json()
    detail = client.get(f"/sessions/{course['id']}", headers=admin).json()

    assert created.status_code == 201, created.text
    assert course["room_name"] == room.name
    assert course["total_students"] == 1
    assert [t["teacher_id"] for t in course["teachers"]] == [teacher.id]
    assert [g["student_count"] for g in course["groups"]] == [1]
    assert detail["my_note"] is None
    assert detail["room_equipments"] == []
    assert session.scalar(select(AuditLog.action).where(AuditLog.entity == "session")) == "CREATE"


def test_double_bookings_are_reported_per_resource(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    room, teacher = make_room(session), make_user(session, "TEACHER")
    promo = make_group(session, campus, group_type="PROMO")
    td = make_group(session, campus, parent_group_id=promo.id)
    taken = {"room_id": room.id, "teachers": [{"teacher_id": teacher.id}]}
    client.post("/sessions", json=session_body(campus, group_ids=[promo.id], **taken), headers=admin)

    # a TD of the promotion is busy while the promotion is
    overlapping = session_body(campus, start=MONDAY_8H + timedelta(minutes=30), group_ids=[td.id], **taken)
    refused = client.post("/sessions", json=overlapping, headers=admin)
    next_door = client.post(
        "/sessions", json=session_body(campus, start=MONDAY_8H + timedelta(minutes=90), **taken), headers=admin
    )

    assert _conflict_types(refused) == {"room_double_booking", "teacher_double_booking", "group_double_booking"}
    assert next_door.status_code == 201  # back to back is not an overlap


def test_unavailabilities_block_a_class(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    room, teacher = make_room(session), make_user(session, "TEACHER")
    morning = {"start_time": MONDAY_8H, "end_time": MONDAY_8H + timedelta(hours=4)}
    save(session, RoomUnavailability(room_id=room.id, **morning))
    save(session, UserUnavailability(user_id=teacher.id, **morning))
    body = session_body(campus, room_id=room.id, teachers=[{"teacher_id": teacher.id}])

    refused = client.post("/sessions", json=body, headers=admin)
    cancelled = client.post("/sessions", json=body | {"status": "CANCELLED"}, headers=admin)

    assert _conflict_types(refused) == {"room_unavailable", "teacher_unavailable"}
    assert cancelled.status_code == 201


def test_capacity_counts_the_students_of_the_subgroups(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    room = make_room(session, capacity=1)
    promo = make_group(session, campus, group_type="PROMO")
    for _ in range(2):
        make_group(session, campus, students=[make_user(session, "STUDENT")], parent_group_id=promo.id)

    refused = client.post(
        "/sessions", json=session_body(campus, room_id=room.id, group_ids=[promo.id]), headers=admin
    )
    without_room = client.post("/sessions", json=session_body(campus, group_ids=[promo.id]), headers=admin)

    assert _conflict_types(refused) == {"room_capacity_exceeded"}
    assert without_room.json()["total_students"] == 2


def test_references_are_checked(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    student = make_user(session, "STUDENT")

    def post(**values) -> int:
        return client.post("/sessions", json=session_body(campus) | values, headers=admin).status_code

    assert post(room_id=999999) == 404
    assert post(teachers=[{"teacher_id": student.id}]) == 422
    assert post(group_ids=[999999]) == 422
    assert post(end_time=MONDAY_8H.isoformat()) == 422


def test_moving_a_class_checks_conflicts_and_replaces_lists(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    room, teacher, other = make_room(session), make_user(session, "TEACHER"), make_user(session, "TEACHER")
    group = make_group(session, campus)
    later = MONDAY_8H + timedelta(hours=3)
    first = client.post("/sessions", json=session_body(campus, room_id=room.id), headers=admin).json()
    second = client.post(
        "/sessions",
        json=session_body(campus, start=later, room_id=room.id, teachers=[{"teacher_id": teacher.id}]),
        headers=admin,
    ).json()
    url = f"/sessions/{second['id']}"

    refused = client.put(url, json={"start_time": first["start_time"], "end_time": first["end_time"]}, headers=admin)
    backwards = client.put(url, json={"end_time": MONDAY_8H.isoformat()}, headers=admin)
    changed = client.put(
        url,
        json={"teachers": [{"teacher_id": other.id, "is_primary": True}], "group_ids": [group.id], "room_id": None},
        headers=admin,
    )

    assert _conflict_types(refused) == {"room_double_booking"}
    assert backwards.status_code == 422
    assert [t["teacher_id"] for t in changed.json()["teachers"]] == [other.id]
    assert [g["group_id"] for g in changed.json()["groups"]] == [group.id]
    assert changed.json()["room_id"] is None
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(url, headers=admin).status_code == 404


def test_list_filters_and_paginates(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    teacher = make_user(session, "TEACHER")
    group = make_group(session, campus)
    room = make_room(session)
    client.post("/sessions", json=session_body(campus, group_ids=[group.id], room_id=room.id), headers=admin)
    client.post(
        "/sessions",
        json=session_body(campus, start=MONDAY_8H + timedelta(days=1), teachers=[{"teacher_id": teacher.id}]),
        headers=admin,
    )

    def count(**params) -> int:
        response = client.get("/sessions", params=params, headers=headers(teacher))
        assert response.status_code == 200, response.text
        return len(response.json())

    assert count() == 2
    assert count(limit=1) == 1
    assert count(group_id=group.id) == count(room_id=room.id) == count(teacher_id=teacher.id) == 1
    assert count(program_id=campus.program.id, semester_id=campus.semester.id, subject_id=campus.subject.id) == 2
    assert count(session_type="td", session_type_id=campus.session_type_id, status="PLANNED") == 2
    assert count(start=(MONDAY_8H + timedelta(days=1)).isoformat()) == 1
    assert count(end=(MONDAY_8H + timedelta(hours=1)).isoformat()) == 1


def test_available_slots_follow_the_school_time_zone(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    room = make_room(session)
    course = client.post("/sessions", json=session_body(campus, minutes=60, room_id=room.id), headers=admin).json()
    # 10:00-12:00 in Paris (UTC+2 early October): the only room is taken
    save(
        session,
        RoomUnavailability(
            room_id=room.id, start_time=MONDAY_8H, end_time=MONDAY_8H + timedelta(hours=2)
        ),
    )

    response = client.get(
        f"/sessions/{course['id']}/available-slots",
        params={"end_date": "2026-10-05", "day_start_hour": 9, "day_end_hour": 12, "step_minutes": 60},
        headers=admin,
    )

    assert response.status_code == 200, response.text
    slots = response.json()["slots"]
    assert slots[0]["start_time"] == "2026-10-05T09:00:00+02:00"
    assert [s["available"] for s in slots] == [True, False, False]
    assert slots[0]["available_room_ids"] == [room.id]
    assert slots[1]["conflicts"] == ["no_room_available"]


def test_available_slots_flag_busy_teachers_and_groups(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    teacher, group = make_user(session, "TEACHER"), make_group(session, campus)
    make_room(session)
    taken = {"teachers": [{"teacher_id": teacher.id}], "group_ids": [group.id]}
    moved = client.post("/sessions", json=session_body(campus, start=MONDAY_8H + timedelta(days=1), **taken), headers=admin)
    client.post("/sessions", json=session_body(campus, **taken), headers=admin)
    url = f"/sessions/{moved.json()['id']}/available-slots"

    week = client.get(url, headers=admin).json()

    assert week["range"] == {"start_date": "2026-10-05", "end_date": "2026-10-09"}
    assert week["slots"][4]["conflicts"] == ["teacher_conflict", "group_conflict"]  # Monday 10:00 in Paris
    assert client.get(url, params={"day_start_hour": 12, "day_end_hour": 9}, headers=admin).status_code == 422
    assert client.get(url, params={"end_date": "2027-01-01"}, headers=admin).status_code == 422
    assert client.get(url, params={"end_date": "2026-10-01"}, headers=admin).status_code == 422
    weekend = {"start_date": "2026-10-10", "end_date": "2026-10-10", "include_weekends": True, "day_end_hour": 24}
    assert client.get(url, params=weekend, headers=admin).json()["slots"]
