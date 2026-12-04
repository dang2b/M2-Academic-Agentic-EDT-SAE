from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import Campus, make_group, make_user


def test_group_hierarchy_refuses_cycles(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    promo = make_group(session, campus, group_type="PROMO", name="M2")
    body = {
        "name": "TD1",
        "group_type": "TD",
        "program_id": campus.program.id,
        "academic_year_id": campus.year.id,
        "parent_group_id": promo.id,
    }

    child = client.post("/groups", json=body, headers=admin).json()
    cycle = client.put(f"/groups/{promo.id}", json={"parent_group_id": child["id"]}, headers=admin)
    unknown = client.post("/groups", json=body | {"program_id": 999999}, headers=admin)
    detail = client.get(f"/groups/{promo.id}", headers=admin).json()
    children = client.get("/groups", params={"parent_group_id": promo.id}, headers=admin).json()

    assert cycle.status_code == 422
    assert unknown.status_code == 422
    assert [g["name"] for g in detail["children"]] == ["TD1"]
    assert [g["name"] for g in children] == ["TD1"]
    detached = client.put(f"/groups/{child['id']}", json={"parent_group_id": None}, headers=admin)
    assert detached.json()["parent_group_id"] is None
    assert client.delete(f"/groups/{child['id']}", headers=admin).status_code == 204


def test_enrolments(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    group = make_group(session, campus)
    first, second = make_user(session, "STUDENT"), make_user(session, "STUDENT")
    teacher = make_user(session, "TEACHER")
    url = f"/groups/{group.id}/students"

    refused = client.post(url, json={"user_ids": [first.id, teacher.id]}, headers=admin)
    added = client.post(url, json={"user_ids": [first.id, second.id, first.id]}, headers=admin)
    again = client.post(url, json={"user_ids": [first.id]}, headers=admin)

    assert refused.status_code == 422
    assert added.json()["added"] == sorted([first.id, second.id])
    assert again.json()["added"] == []
    assert client.get(f"/groups/{group.id}", headers=admin).json()["student_count"] == 2
    assert len(client.get(url, headers=admin).json()) == 2
    assert client.delete(f"{url}/{first.id}", headers=admin).status_code == 204
    assert client.delete(f"{url}/{first.id}", headers=admin).status_code == 404
    assert client.delete(url, params={"user_id": [second.id]}, headers=admin).status_code == 204
    assert client.get(url, headers=admin).json() == []
