"""Personal notes, calendar export, notifications, audit history and the generation contract."""
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from services.ics import escape, fold
from tests.factories import Campus, headers, make_group, make_user, session_body


def _course(client: TestClient, admin: dict, campus: Campus, **values) -> int:
    response = client.post("/sessions", json=session_body(campus, **values), headers=admin)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_a_note_is_seen_by_its_author_only(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    author, other = headers(make_user(session, "STUDENT")), headers(make_user(session, "STUDENT"))
    course = _course(client, admin, campus)
    url = f"/sessions/{course}/notes/me"

    client.put(url, json={"content": "faire TD 3"}, headers=author)
    rewritten = client.put(url, json={"content": "faire TD 4"}, headers=author)

    assert rewritten.json()["content"] == "faire TD 4"
    assert client.get(url, headers=author).json()["content"] == "faire TD 4"
    assert client.get(f"/sessions/{course}", headers=author).json()["my_note"]["content"] == "faire TD 4"
    assert client.get(url, headers=other).status_code == 404
    assert client.get(url, headers=admin).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.delete(url, headers=author).status_code == 204


def test_calendar_feed_holds_the_classes_of_the_parent_groups(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    pupil = make_user(session, "STUDENT")
    promo = make_group(session, campus, group_type="PROMO", name="Promo M2")
    make_group(session, campus, students=[pupil], parent_group_id=promo.id)
    _course(client, admin, campus, group_ids=[promo.id], comment="Salle; à confirmer,\nmerci")

    token = client.post("/calendar/token", headers=headers(pupil)).json()
    same = client.post("/calendar/token", headers=headers(pupil)).json()
    feed = client.get(token["ics_url"])
    renewed = client.post("/calendar/token", json={"regenerate": True}, headers=headers(pupil)).json()

    assert same["export_token"] == token["export_token"]
    assert feed.headers["content-type"].startswith("text/calendar")
    unfolded = feed.text.replace("\r\n ", "")
    assert "SUMMARY:[TD] ALGO - Algorithmique" in unfolded
    assert "DTSTART:20261005T080000Z" in unfolded
    assert "Groupe(s) : Promo M2" in unfolded
    assert "Salle\\; à confirmer\\,\\nmerci" in unfolded
    assert renewed["export_token"] != token["export_token"]
    assert client.get(token["ics_url"]).status_code == 404


def test_ics_lines_are_folded_and_cannot_be_injected() -> None:
    folded = fold("DESCRIPTION:" + "é" * 100)

    assert all(len(line.encode()) <= 75 for line in folded.split("\r\n"))
    assert folded.replace("\r\n ", "") == "DESCRIPTION:" + "é" * 100
    assert "\r" not in escape("a\rEND:VEVENT")


def test_notifications_reach_a_group_and_stay_private(
    client: TestClient, session: Session, admin: dict, campus: Campus
) -> None:
    first, second = make_user(session, "STUDENT"), make_user(session, "STUDENT")
    promo = make_group(session, campus, group_type="PROMO")
    make_group(session, campus, students=[first, second], parent_group_id=promo.id)
    teacher = headers(make_user(session, "TEACHER"))

    sent = client.post("/notifications", json={"group_id": promo.id, "content": "Cours déplacé"}, headers=teacher)
    mine = client.get("/notifications/me", params={"channel": "IN_APP"}, headers=headers(first)).json()
    url = f"/notifications/{mine[0]['id']}"

    assert sent.json()["created_count"] == 2
    assert client.put(f"{url}/read", headers=headers(second)).status_code == 404
    assert client.delete(url, headers=headers(second)).status_code == 404
    assert client.put(f"{url}/read", headers=headers(first)).json()["read_at"] is not None
    assert client.get("/notifications/me", params={"unread_only": True}, headers=headers(first)).json() == []
    assert client.put("/notifications/me/read-all", headers=headers(second)).json() == {"updated_count": 1}
    assert client.delete(url, headers=admin).status_code == 204


def test_notifications_need_a_recipient(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    empty = make_group(session, campus)
    user = make_user(session)

    assert client.post("/notifications", json={"content": "x"}, headers=admin).status_code == 422
    assert client.post("/notifications", json={"group_id": empty.id, "content": "x"}, headers=admin).status_code == 422
    direct = client.post("/notifications", json={"user_id": user.id, "content": "x"}, headers=admin)
    assert direct.status_code == 201
    assert direct.json()["notifications"][0]["sent_at"]


def test_audit_history(client: TestClient, session: Session, admin: dict, campus: Campus) -> None:
    course = _course(client, admin, campus)

    logs = client.get(
        "/audit-logs", params={"entity": "SESSION", "action": "create", "entity_id": course}, headers=admin
    ).json()

    assert logs[0]["actor_email"].endswith("@example.com")
    assert logs[0]["payload"]["subject_id"] == campus.subject.id
    assert client.get(f"/audit-logs/{logs[0]['id']}", headers=admin).status_code == 200
    assert client.get("/audit-logs/999999", headers=admin).status_code == 404


def test_generation_validates_its_input_then_answers_not_implemented(
    client: TestClient, admin: dict, campus: Campus
) -> None:
    body = {"semester_id": campus.semester.id}

    assert client.post("/schedules/generate", json=body, headers=admin).status_code == 501
    assert client.post("/schedules/generate", json={"semester_id": 999999}, headers=admin).status_code == 404
    assert client.post("/schedules/generate", json=body | {"algorithm": "magic"}, headers=admin).status_code == 422
