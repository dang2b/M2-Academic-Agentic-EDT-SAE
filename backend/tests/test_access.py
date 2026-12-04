"""Every route is protected, except the few meant to be public."""
import re

import pytest
from fastapi.testclient import TestClient

from main import app

PUBLIC = {
    ("get", "/health"),
    ("post", "/auth/login"),
    ("post", "/auth/refresh"),
    ("get", "/calendar/ics/{export_token}"),
}
ROUTES = sorted((method, path) for path, methods in app.openapi()["paths"].items() for method in methods)
STAFF_ONLY = [
    ("get", "/users"),
    ("post", "/users"),
    ("put", "/users/1/roles"),
    ("post", "/academic-years"),
    ("post", "/programs"),
    ("delete", "/subjects/1"),
    ("post", "/subjects/1/volumes"),
    ("post", "/groups"),
    ("get", "/groups/1/students"),
    ("post", "/rooms"),
    ("delete", "/equipments/1"),
    ("post", "/sessions"),
    ("delete", "/sessions/1"),
    ("post", "/schedules/generate"),
    ("post", "/notifications"),
    ("get", "/audit-logs"),
]


@pytest.mark.parametrize(("method", "path"), [route for route in ROUTES if route not in PUBLIC])
def test_route_requires_a_token(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, re.sub(r"\{[^}]+\}", "1", path))

    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), STAFF_ONLY)
def test_students_are_refused(client: TestClient, student: dict, method: str, path: str) -> None:
    assert client.request(method, path, headers=student).status_code == 403
