from fastapi.testclient import TestClient

from tests.factories import Campus

YEAR = {"label": "2027-2028", "start_date": "2027-09-01", "end_date": "2028-06-30"}


def test_years_and_semesters_stay_consistent(client: TestClient, admin: dict) -> None:
    year = client.post("/academic-years", json=YEAR, headers=admin).json()
    base_url = f"/academic-years/{year['id']}"
    inside = {"label": "S1", "start_date": "2027-09-01", "end_date": "2028-01-31"}
    outside = inside | {"start_date": "2027-08-01"}

    semester = client.post(f"{base_url}/semesters", json=inside, headers=admin)
    refused = client.post(f"{base_url}/semesters", json=outside, headers=admin)
    reversed_dates = client.put(base_url, json={"end_date": "2027-01-01"}, headers=admin)
    renamed = client.put(f"/semesters/{semester.json()['id']}", json={"label": "Automne"}, headers=admin)

    assert semester.status_code == 201
    assert refused.status_code == 422
    assert reversed_dates.status_code == 422
    assert renamed.json()["label"] == "Automne"
    assert [s["label"] for s in client.get(f"{base_url}/semesters", headers=admin).json()] == ["Automne"]
    assert client.get(base_url, headers=admin).json()["label"] == YEAR["label"]
    assert YEAR["label"] in [y["label"] for y in client.get("/academic-years", headers=admin).json()]
    assert client.delete(f"/semesters/{semester.json()['id']}", headers=admin).status_code == 204


def test_programs_and_subjects(client: TestClient, admin: dict, campus: Campus) -> None:
    program = client.post("/programs", json={"name": "Data", "level": "M1"}, headers=admin).json()
    subject_body = {"code": "BDD", "title": "Bases de données", "semester_id": campus.semester.id}
    url = f"/programs/{program['id']}/subjects"

    subject = client.post(url, json=subject_body, headers=admin)
    duplicate = client.post(url, json=subject_body, headers=admin)
    by_level = client.get("/programs", params={"level": "M1"}, headers=admin)
    cleared = client.put(f"/programs/{program['id']}", json={"level": None}, headers=admin)
    renamed = client.put(f"/subjects/{subject.json()['id']}", json={"title": "SQL"}, headers=admin)

    assert subject.status_code == 201
    assert duplicate.status_code == 409
    assert [p["name"] for p in by_level.json()] == ["Data"]
    assert cleared.json() == {"id": program["id"], "name": "Data", "level": None}
    assert renamed.json()["title"] == "SQL"
    assert [s["code"] for s in client.get(url, headers=admin).json()] == ["BDD"]
    assert client.get(f"/programs/{program['id']}", headers=admin).status_code == 200
    assert client.get("/programs/999999", headers=admin).status_code == 404


def test_a_semester_still_used_by_a_subject_cannot_be_deleted(client: TestClient, admin: dict, campus: Campus) -> None:
    refused = client.delete(f"/semesters/{campus.semester.id}", headers=admin)

    assert refused.status_code == 409
    assert client.delete(f"/subjects/{campus.subject.id}", headers=admin).status_code == 204
    assert client.delete(f"/semesters/{campus.semester.id}", headers=admin).status_code == 204


def test_planned_volumes(client: TestClient, admin: dict, campus: Campus) -> None:
    url = f"/subjects/{campus.subject.id}/volumes"
    body = {"session_type_id": campus.session_type_id, "planned_hours": 22.5}

    created = client.post(url, json=body, headers=admin)
    duplicate = client.post(url, json=body, headers=admin)
    volume_url = f"/subject-volumes/{created.json()['id']}"
    updated = client.put(volume_url, json={"planned_hours": 30}, headers=admin)

    assert created.json()["session_type_code"] == "TD"
    assert created.json()["planned_hours"] == 22.5
    assert duplicate.status_code == 409
    assert updated.json()["planned_hours"] == 30
    assert len(client.get(url, headers=admin).json()) == 1
    assert client.get(f"/subjects/{campus.subject.id}", headers=admin).json()["code"] == "ALGO"
    assert [t["code"] for t in client.get("/session-types", headers=admin).json()] == ["CM", "TD", "TP", "EXAM"]
    assert client.delete(volume_url, headers=admin).status_code == 204
