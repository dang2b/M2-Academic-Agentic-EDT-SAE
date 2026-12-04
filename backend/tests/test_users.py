from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import headers, make_user

NEW_USER = {"last_name": "Durand", "first_name": "Alice", "email": "alice@example.com", "password": "s3cret-pass"}


def test_admin_creates_an_account_that_can_log_in(client: TestClient, admin: dict) -> None:
    created = client.post("/users", json=NEW_USER | {"roles": ["STUDENT"]}, headers=admin)
    login = client.post("/auth/login", json={"email": NEW_USER["email"], "password": NEW_USER["password"]})

    assert created.status_code == 201
    assert created.json()["roles"] == ["STUDENT"]
    assert "password" not in created.text
    assert login.status_code == 200


def test_the_same_address_in_another_case_is_a_duplicate(client: TestClient, admin: dict) -> None:
    client.post("/users", json=NEW_USER, headers=admin)

    duplicate = client.post("/users", json=NEW_USER | {"email": "ALICE@example.com"}, headers=admin)

    assert duplicate.status_code == 409


def test_invalid_accounts_are_refused_without_leaving_anything(client: TestClient, admin: dict) -> None:
    unknown_role = client.post("/users", json=NEW_USER | {"roles": ["KING"]}, headers=admin)
    too_long_for_bcrypt = client.post("/users", json=NEW_USER | {"password": "é" * 40}, headers=admin)

    assert unknown_role.status_code == 422
    assert too_long_for_bcrypt.status_code == 422
    assert client.get("/users", params={"q": "alice"}, headers=admin).json() == []


def test_list_filters_by_role_activity_and_text(client: TestClient, session: Session, admin: dict) -> None:
    make_user(session, "TEACHER", last_name="Martin")
    make_user(session, "TEACHER", last_name="Marchand", is_active=False)
    make_user(session, "STUDENT", last_name="Marin")

    found = client.get("/users", params={"role": "TEACHER", "is_active": True, "q": "mar"}, headers=admin)
    wildcard = client.get("/users", params={"q": "%"}, headers=admin)

    assert [u["last_name"] for u in found.json()] == ["Martin"]
    assert wildcard.json() == []  # searched literally


def test_admin_updates_changes_roles_and_deletes(client: TestClient, session: Session, admin: dict) -> None:
    user = make_user(session, "STUDENT")

    renamed = client.put(f"/users/{user.id}", json={"first_name": "Bob", "password": "new-password"}, headers=admin)
    promoted = client.put(f"/users/{user.id}/roles", json={"roles": ["TEACHER", "MANAGER"]}, headers=admin)
    deleted = client.delete(f"/users/{user.id}", headers=admin)

    assert renamed.json()["first_name"] == "Bob"
    assert promoted.json()["roles"] == ["MANAGER", "TEACHER"]
    assert deleted.status_code == 204
    assert client.put(f"/users/{user.id}", json={}, headers=admin).status_code == 404


def test_admin_cannot_lock_themselves_out(client: TestClient, session: Session) -> None:
    me = make_user(session, "ADMIN")
    mine = headers(me)

    assert client.put(f"/users/{me.id}", json={"is_active": False}, headers=mine).status_code == 400
    assert client.put(f"/users/{me.id}/roles", json={"roles": []}, headers=mine).status_code == 400
    assert client.delete(f"/users/{me.id}", headers=mine).status_code == 400
