from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import load_settings, settings
from models.users import AuditLog
from security import ALGORITHM, create_token
from tests.factories import PASSWORD, make_user


def _login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_gives_tokens_that_open_the_profile_and_is_audited(client: TestClient, session: Session) -> None:
    user = make_user(session, "TEACHER", email="prof@example.com")

    tokens = _login(client, "PROF@example.com").json()
    me = client.get("/users/me", headers=_bearer(tokens["access_token"]))

    assert tokens["token_type"] == "bearer"
    assert me.json()["roles"] == ["TEACHER"]
    assert "password_hash" not in me.json()
    assert session.scalar(select(AuditLog.action).where(AuditLog.actor_user_id == user.id)) == "LOGIN"


@pytest.mark.parametrize("password", ["wrong-password", "x" * 100])
def test_login_refuses_a_wrong_password(client: TestClient, session: Session, password: str) -> None:
    make_user(session, email="someone@example.com")

    assert _login(client, "someone@example.com", password).status_code == 401
    assert _login(client, "nobody@example.com", password).status_code == 401


def test_a_disabled_account_cannot_log_in_nor_use_its_token(client: TestClient, session: Session) -> None:
    user = make_user(session, email="gone@example.com", is_active=False)

    assert _login(client, "gone@example.com").status_code == 403
    assert client.get("/users/me", headers=_bearer(create_token(user.id, "access"))).status_code == 401


def test_a_refresh_token_is_used_only_once(client: TestClient, session: Session) -> None:
    refresh = create_token(make_user(session).id, "refresh")

    first = client.post("/auth/refresh", json={"refresh_token": refresh})
    second = client.post("/auth/refresh", json={"refresh_token": refresh})

    assert first.status_code == 200
    assert second.status_code == 401


def test_logout_revokes_both_tokens(client: TestClient, session: Session) -> None:
    user = make_user(session)
    access, refresh = create_token(user.id, "access"), create_token(user.id, "refresh")

    logout = client.post("/auth/logout", json={"refresh_token": refresh}, headers=_bearer(access))

    assert logout.status_code == 204
    assert client.get("/users/me", headers=_bearer(access)).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": refresh}).status_code == 401


def test_tokens_of_the_wrong_kind_signature_or_age_are_refused(client: TestClient, session: Session) -> None:
    user = make_user(session)
    claims = jwt.decode(create_token(user.id, "access"), settings.jwt_secret, algorithms=[ALGORITHM])
    forged = jwt.encode(claims, "another-key-of-more-than-32-characters", algorithm=ALGORITHM)
    expired = jwt.encode(
        claims | {"exp": claims["exp"] - int(timedelta(days=1).total_seconds())},
        settings.jwt_secret,
        algorithm=ALGORITHM,
    )

    for token in (create_token(user.id, "refresh"), forged, expired, "not-a-token"):
        assert client.get("/users/me", headers=_bearer(token)).status_code == 401


@pytest.mark.parametrize("secret", ["", "too-short"])
def test_the_application_refuses_to_start_without_a_strong_secret(monkeypatch: pytest.MonkeyPatch, secret: str) -> None:
    monkeypatch.setenv("JWT_SECRET", secret)

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        load_settings()
