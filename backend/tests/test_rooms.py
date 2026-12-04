from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import make_room


def test_rooms_with_their_equipment(client: TestClient, session: Session, admin: dict) -> None:
    small = make_room(session, capacity=10, name="B12", building="Nord")
    body = {"name": "Amphi A", "capacity": 200, "room_type": "AMPHI", "building": "Sud"}

    amphi = client.post("/rooms", json=body, headers=admin)
    duplicate = client.post("/rooms", json=body, headers=admin)
    projector = client.post("/equipments", json={"label": "Vidéoprojecteur"}, headers=admin).json()
    links = f"/rooms/{amphi.json()['id']}/equipments"
    added = client.post(links, json={"equipment_id": projector["id"]}, headers=admin)
    updated = client.put(f"{links}/{projector['id']}", json={"quantity": 2}, headers=admin)

    def names(**params) -> list[str]:
        return [r["name"] for r in client.get("/rooms", params=params, headers=admin).json()]

    assert amphi.status_code == 201
    assert duplicate.status_code == 409
    assert added.json()["label"] == "Vidéoprojecteur"
    assert updated.json()["quantity"] == 2
    assert client.get(links, headers=admin).json()[0]["quantity"] == 2
    assert client.get(f"/rooms/{amphi.json()['id']}", headers=admin).json()["equipments"][0]["quantity"] == 2
    assert names(min_capacity=100) == ["Amphi A"]
    assert names(equipment_id=projector["id"]) == ["Amphi A"]
    assert names(q="nor") == ["B12"]
    assert names(building="Sud", room_type="AMPHI") == ["Amphi A"]
    assert client.delete(f"{links}/{projector['id']}", headers=admin).status_code == 204
    assert client.put(f"/rooms/{small.id}", json={"building": None}, headers=admin).json()["building"] is None
    assert client.delete(f"/rooms/{small.id}", headers=admin).status_code == 204


def test_equipment_catalogue(client: TestClient, admin: dict) -> None:
    equipment = client.post("/equipments", json={"label": "Tableau"}, headers=admin).json()
    url = f"/equipments/{equipment['id']}"

    assert client.put(url, json={"label": "Tableau blanc"}, headers=admin).json()["label"] == "Tableau blanc"
    assert client.get(url, headers=admin).status_code == 200
    assert len(client.get("/equipments", headers=admin).json()) == 1
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(url, headers=admin).status_code == 404


def test_room_unavailabilities(client: TestClient, session: Session, admin: dict) -> None:
    room = make_room(session)
    url = f"/rooms/{room.id}/unavailabilities"
    works = {"start_time": "2026-10-05T08:00:00Z", "end_time": "2026-10-05T12:00:00Z", "reason": "Travaux"}

    created = client.post(url, json=works, headers=admin)
    without_zone = client.post(url, json=works | {"start_time": "2026-10-05T08:00:00"}, headers=admin)
    reversed_times = client.post(url, json=works | {"end_time": "2026-10-05T07:00:00Z"}, headers=admin)
    later = client.get(url, params={"start": "2026-10-06T00:00:00Z"}, headers=admin)
    during = client.get(url, params={"end": "2026-10-05T09:00:00Z"}, headers=admin)

    assert created.status_code == 201
    assert without_zone.status_code == 422
    assert reversed_times.status_code == 422
    assert later.json() == []
    assert len(during.json()) == 1
    assert client.delete(f"/room-unavailabilities/{created.json()['id']}", headers=admin).status_code == 204
