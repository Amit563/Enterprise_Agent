from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.passwords import hash_password
from app.auth.service import change_role, cleanup_expired_sessions, deactivate_user
from app.auth.tokens import create_access_token, utcnow
from app.authorization.permissions import Permission, permissions_for_role
from app.core.config import Settings
from app.main import create_app
from app.models import AuthSession, User

PASSWORD = "A secure synthetic test password 2026!"
NEW_PASSWORD = "A different secure synthetic password 2026!"


@pytest.fixture
def auth_settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={
            "auth_enabled": True,
            "auth_jwt_secret": "test-only-secret-that-is-at-least-thirty-two-bytes",
            "auth_refresh_token_expire_days": 2,
            "auth_session_absolute_days": 2,
        }
    )


@pytest.fixture
def auth_client(auth_settings: Settings) -> TestClient:
    with TestClient(create_app(auth_settings)) as client:
        yield client


def create_user(
    client: TestClient, username: str, role: str = "EMPLOYEE", active: bool = True
) -> User:
    with client.app.state.session_factory() as session:
        user = User(
            username=username,
            password_hash=hash_password(PASSWORD),
            role_code=role,
            is_active=active,
        )
        session.add(user)
        session.commit()
        return user


def csrf(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("company_ai_csrf", "")}


def restore_refresh_cookie(client: TestClient, token: str) -> None:
    cookies = [
        cookie
        for cookie in client.cookies.jar
        if cookie.name == "company_ai_refresh" and cookie.path == "/api/v1/auth"
    ]
    assert len(cookies) == 1
    cookie = cookies[0]
    client.cookies.set(cookie.name, token, domain=cookie.domain, path=cookie.path)


def login(client: TestClient, username: str) -> dict[str, object]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


def test_rbac_all_roles_and_hr_least_privilege() -> None:
    assert Permission.USER_MANAGE not in permissions_for_role("EMPLOYEE")
    assert Permission.LEAVE_APPROVE_TEAM in permissions_for_role("MANAGER")
    assert Permission.EMPLOYEE_MANAGE in permissions_for_role("HR")
    assert Permission.SALARY_READ_ANY not in permissions_for_role("HR")
    assert Permission.SALARY_READ_ANY not in permissions_for_role("ADMIN")


def test_inactive_account_is_denied(auth_client: TestClient) -> None:
    create_user(auth_client, "inactive", active=False)
    response = auth_client.post(
        "/api/v1/auth/login", json={"username": "inactive", "password": PASSWORD}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password."


def test_rotation_reuse_logout_and_hash_storage(auth_client: TestClient) -> None:
    user = create_user(auth_client, "employee")
    initial = login(auth_client, user.username)
    original = auth_client.cookies.get("company_ai_refresh")
    assert original is not None
    with auth_client.app.state.session_factory() as session:
        first = session.scalar(select(AuthSession).where(AuthSession.user_id == user.id))
        assert first is not None and first.refresh_token_hash != original
        session_id = first.session_id
    assert auth_client.post("/api/v1/auth/refresh", headers=csrf(auth_client)).status_code == 200
    with auth_client.app.state.session_factory() as session:
        rows = session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all()
        assert len(rows) == 2 and {row.session_id for row in rows} == {session_id}
    restore_refresh_cookie(auth_client, original)
    assert auth_client.post("/api/v1/auth/refresh", headers=csrf(auth_client)).status_code == 401
    with auth_client.app.state.session_factory() as session:
        assert all(row.revoked_at is not None for row in session.scalars(select(AuthSession)))
    assert (
        auth_client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {initial['access_token']}"}
        ).status_code
        == 401
    )


def test_csrf_logout_password_and_lifecycle_revocation(auth_client: TestClient) -> None:
    user = create_user(auth_client, "lifecycle")
    data = login(auth_client, user.username)
    authorization = {"Authorization": f"Bearer {data['access_token']}"}
    assert auth_client.post("/api/v1/auth/logout", headers=authorization).status_code == 403
    changed = auth_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers={**authorization, **csrf(auth_client)},
    )
    assert changed.status_code == 204
    assert auth_client.get("/api/v1/auth/me", headers=authorization).status_code == 401
    with auth_client.app.state.session_factory() as session:
        loaded = session.get(User, user.id)
        assert loaded is not None
        change_role(session, user=loaded, role_code="HR", request_id=None)
        assert loaded.token_version == 3
        deactivate_user(session, user=loaded, request_id=None)
        assert not loaded.is_active and loaded.token_version == 4


def test_absolute_expiry_and_session_check(
    auth_client: TestClient, auth_settings: Settings
) -> None:
    user = create_user(auth_client, "expired")
    login(auth_client, user.username)
    with auth_client.app.state.session_factory() as session:
        row = session.scalar(select(AuthSession).where(AuthSession.user_id == user.id))
        assert row is not None
        row.absolute_expires_at = utcnow() - timedelta(seconds=1)
        session.commit()
        loaded = session.get(User, user.id)
        assert loaded is not None
        token = create_access_token(
            auth_settings, user_id=user.id, session_id="missing", token_version=loaded.token_version
        )
    assert auth_client.post("/api/v1/auth/refresh", headers=csrf(auth_client)).status_code == 401
    assert (
        auth_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == 401
    )


def test_login_account_and_source_rate_limiting(auth_client: TestClient) -> None:
    create_user(auth_client, "limited")
    for _ in range(4):
        assert (
            auth_client.post(
                "/api/v1/auth/login", json={"username": "limited", "password": "wrong"}
            ).status_code
            == 401
        )
    assert (
        auth_client.post(
            "/api/v1/auth/login", json={"username": "limited", "password": "wrong"}
        ).status_code
        == 429
    )


def test_expired_rotated_family_cleanup_is_fk_safe(auth_client: TestClient) -> None:
    user = create_user(auth_client, "cleanup")
    login(auth_client, user.username)
    assert auth_client.post("/api/v1/auth/refresh", headers=csrf(auth_client)).status_code == 200
    with auth_client.app.state.session_factory() as session:
        rows = session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all()
        for row in rows:
            row.absolute_expires_at = utcnow() - timedelta(seconds=1)
        session.commit()
        assert cleanup_expired_sessions(session) == 2
        assert (
            session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all() == []
        )
