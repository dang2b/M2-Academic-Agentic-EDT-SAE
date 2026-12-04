from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import Campus, headers, make_user

AWAY = {"start_time": "2026-10-05T08:00:00Z", "end_time": "2026-10-05T12:00:00Z", "reason": "Colloque"}


def test_teacher_manages_their_own_unavailabilities(client: TestClient, session: Session) -> None:
    teacher, other = make_user(session, "TEACHER"), make_user(session, "TEACHER")
    url = f"/users/{teacher.id}/unavailabilities"

    created = client.post(url, json=AWAY, headers=headers(teacher))
    item = f"/user-unavailabilities/{created.json()['id']}"

    assert created.status_code == 201
    assert len(client.get(url, params={"start": AWAY["start_time"]}, headers=headers(teacher)).json()) == 1
    assert client.get(url, headers=headers(other)).status_code == 403
    assert client.post(url, json=AWAY, headers=headers(other)).status_code == 403
    assert client.delete(item, headers=headers(other)).status_code == 404  # existence not revealed
    assert client.delete(item, headers=headers(teacher)).status_code == 204


def test_staff_reaches_anyone(client: TestClient, session: Session, admin: dict) -> None:
    teacher = make_user(session, "TEACHER")

    assert client.post(f"/users/{teacher.id}/unavailabilities", json=AWAY, headers=admin).status_code == 201
    assert client.get("/users/999999/unavailabilities", headers=admin).status_code == 404


def test_teacher_preferences(client: TestClient, session: Session, campus: Campus) -> None:
    teacher, other = make_user(session, "TEACHER"), make_user(session, "TEACHER")
    student = make_user(session, "STUDENT")
    url = f"/teachers/{teacher.id}/preferences"
    body = {"subject_id": campus.subject.id, "day_of_week": 2, "time_slot": "MORNING", "priority": 3}

    created = client.post(url, json=body, headers=headers(teacher))
    item = f"/teacher-preferences/{created.json()['id']}"
    updated = client.put(item, json={"subject_id": None, "priority": None}, headers=headers(teacher))
    not_a_teacher = client.get(f"/teachers/{student.id}/preferences", headers=headers(student))

    assert created.json()["subject_code"] == "ALGO"
    assert updated.json()["subject_code"] is None
    assert updated.json()["priority"] == 3
    assert not_a_teacher.status_code == 422
    assert len(client.get(url, headers=headers(teacher)).json()) == 1
    assert client.get(url, headers=headers(other)).status_code == 403
    assert client.put(item, json={"priority": 1}, headers=headers(other)).status_code == 404
    assert client.delete(item, headers=headers(other)).status_code == 404
    assert client.delete(item, headers=headers(teacher)).status_code == 204
