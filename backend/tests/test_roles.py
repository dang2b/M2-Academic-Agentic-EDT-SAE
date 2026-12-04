from fastapi.testclient import TestClient


def test_list_roles_returns_reference_roles_in_id_order(client: TestClient, student: dict) -> None:
    response = client.get("/roles", headers=student)

    assert response.status_code == 200
    assert [r["code"] for r in response.json()] == ["ADMIN", "MANAGER", "TEACHER", "STUDENT"]
    assert set(response.json()[0]) == {"id", "code", "label"}


def test_list_roles_paginates(client: TestClient, student: dict) -> None:
    response = client.get("/roles", params={"limit": 2, "offset": 1}, headers=student)

    assert [r["code"] for r in response.json()] == ["MANAGER", "TEACHER"]


def test_list_roles_rejects_a_limit_above_the_maximum(client: TestClient, student: dict) -> None:
    assert client.get("/roles", params={"limit": 201}, headers=student).status_code == 422
