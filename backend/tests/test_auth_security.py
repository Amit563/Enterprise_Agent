from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.passwords import hash_password, verify_password
from app.auth.service import (
    AuthenticationError,
    change_role,
    create_session,
    deactivate_user,
    rotate_refresh_token,
)
from app.auth.tokens import create_access_token, decode_access_token, utcnow
from app.authorization.permissions import Permission, permissions_for_role
from app.authorization.policies import can_access_employee
from app.core.config import Settings
from app.main import create_app
from app.models import AuditLog, AuthSession, Department, Employee, User

PASSWORD = "A secure synthetic security test password 2026!"


@pytest.fixture
def auth_settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={
            "auth_enabled": True,
            "auth_jwt_secret": "security-test-secret-that-is-at-least-thirty-two-bytes",
            "auth_refresh_token_expire_days": 2,
            "auth_session_absolute_days": 2,
        }
    )


@pytest.fixture
def client(auth_settings: Settings) -> TestClient:
    with TestClient(create_app(auth_settings)) as test_client:
        yield test_client


def add_user(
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


def login(client: TestClient, username: str) -> dict[str, object]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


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


@pytest.mark.parametrize(
    "mutation", ["issuer", "audience", "missing_session", "wrong_type", "expired"]
)
def test_invalid_access_token_claims_are_rejected(
    client: TestClient, auth_settings: Settings, mutation: str
) -> None:
    user = add_user(client, "jwt-user")
    with client.app.state.session_factory() as session:
        _, auth_session = create_session(session, user=user, settings=auth_settings, source="test")
        session.commit()
    payload = jwt.decode(
        create_access_token(
            auth_settings,
            user_id=user.id,
            session_id=auth_session.session_id,
            token_version=1,
        ),
        auth_settings.auth_jwt_secret,
        algorithms=["HS256"],
        options={"verify_signature": False},
    )
    if mutation == "issuer":
        payload["iss"] = "wrong"
    elif mutation == "audience":
        payload["aud"] = "wrong"
    elif mutation == "missing_session":
        del payload["sid"]
    elif mutation == "wrong_type":
        payload["typ"] = "refresh"
    else:
        payload["exp"] = utcnow() - timedelta(seconds=1)
    token = jwt.encode(payload, auth_settings.auth_jwt_secret, algorithm="HS256")
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == 401
    )


def test_invalid_signature_and_unsupported_algorithm_are_rejected(
    auth_settings: Settings,
) -> None:
    token = create_access_token(auth_settings, user_id="u", session_id="s", token_version=1)
    payload = jwt.decode(token, options={"verify_signature": False})
    bad_signature = jwt.encode(
        payload,
        "different-secret-that-is-at-least-thirty-two-bytes",
        algorithm="HS256",
    )
    with pytest.raises(ValueError):
        decode_access_token(auth_settings, bad_signature)
    unsigned = jwt.encode(payload, key="", algorithm="none")
    with pytest.raises(ValueError):
        decode_access_token(auth_settings, unsigned)


def test_token_version_and_session_revocation_are_enforced(
    client: TestClient, auth_settings: Settings
) -> None:
    user = add_user(client, "revoked")
    data = login(client, user.username)
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    with client.app.state.session_factory() as session:
        loaded = session.get(User, user.id)
        assert loaded is not None
        loaded.token_version += 1
        session.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_independent_connection_refresh_race_has_single_successor(
    client: TestClient, auth_settings: Settings
) -> None:
    user = add_user(client, "race")
    login(client, user.username)
    refresh_token = client.cookies.get("company_ai_refresh")
    assert refresh_token is not None
    factory = client.app.state.session_factory
    barrier = threading.Barrier(2)

    def rotate() -> str:
        with factory() as session:
            barrier.wait()
            try:
                rotate_refresh_token(
                    session,
                    token=refresh_token,
                    settings=auth_settings,
                    request_id=None,
                    source="race",
                )
                return "ok"
            except AuthenticationError:
                return "denied"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: rotate(), range(2)))
    assert results.count("ok") == 1
    with factory() as session:
        rows = session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all()
        assert len(rows) == 2
        assert sum(row.replaced_by_session_id is None for row in rows) == 1


def test_reuse_audit_commits_on_authentication_error(client: TestClient) -> None:
    user = add_user(client, "replay")
    login(client, user.username)
    original = client.cookies.get("company_ai_refresh")
    assert client.post("/api/v1/auth/refresh", headers=csrf(client)).status_code == 200
    restore_refresh_cookie(client, original)
    assert client.post("/api/v1/auth/refresh", headers=csrf(client)).status_code == 401
    with client.app.state.session_factory() as session:
        events = session.scalars(
            select(AuditLog).where(AuditLog.action == "AUTH_TOKEN_REUSE_DETECTED")
        ).all()
        assert len(events) == 1
        assert all(
            row.revoked_at is not None
            for row in session.scalars(select(AuthSession).where(AuthSession.user_id == user.id))
        )


def test_audit_events_are_redacted_and_security_denials_are_recorded(client: TestClient) -> None:
    user = add_user(client, "audit")
    assert (
        client.post(
            "/api/v1/auth/login", json={"username": user.username, "password": "wrong"}
        ).status_code
        == 401
    )
    data = login(client, user.username)
    assert (
        client.post(
            "/api/v1/auth/logout", headers={"Authorization": f"Bearer {data['access_token']}"}
        ).status_code
        == 403
    )
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "rate", "password": "wrong"})
    with client.app.state.session_factory() as session:
        logs = session.scalars(select(AuditLog)).all()
        actions = {item.action for item in logs}
        assert {
            "AUTH_LOGIN_FAILURE",
            "AUTH_LOGIN_SUCCESS",
            "AUTH_CSRF_DENIED",
            "AUTH_RATE_LIMITED",
        }.issubset(actions)
        serialized = " ".join(str(item.metadata_redacted) for item in logs)
        assert PASSWORD not in serialized and "wrong" not in serialized
        assert data["access_token"] not in serialized


def test_last_active_admin_protection_and_role_change(client: TestClient) -> None:
    administrator = add_user(client, "admin", role="ADMIN")
    with client.app.state.session_factory() as session:
        admin = session.get(User, administrator.id)
        assert admin is not None
        with pytest.raises(ValueError, match="last active administrator"):
            deactivate_user(session, user=admin, request_id=None)
        session.rollback()
        second = User(
            username="admin2",
            password_hash=hash_password(PASSWORD),
            role_code="ADMIN",
            is_active=True,
        )
        session.add(second)
        session.commit()
        admin = session.get(User, administrator.id)
        assert admin is not None
        change_role(session, user=admin, role_code="HR", request_id=None)
        assert admin.role_code == "HR"


def test_permission_registry_and_record_policy(client: TestClient) -> None:
    assert permissions_for_role("UNKNOWN") == frozenset()
    assert Permission.SALARY_READ_ANY not in permissions_for_role("MANAGER")
    assert Permission.SALARY_READ_ANY not in permissions_for_role("HR")
    assert Permission.EMPLOYEE_MANAGE not in permissions_for_role("ADMIN")
    with client.app.state.session_factory() as session:
        department = Department(code="T", name="Test")
        session.add(department)
        session.flush()
        manager = Employee(
            employee_number="M",
            department_id=department.id,
            first_name="M",
            last_name="M",
            email="m@test",
            job_title="M",
            status="ACTIVE",
            hire_date=utcnow().date(),
        )
        session.add(manager)
        session.flush()
        direct = Employee(
            employee_number="D",
            department_id=department.id,
            manager_id=manager.id,
            first_name="D",
            last_name="D",
            email="d@test",
            job_title="D",
            status="ACTIVE",
            hire_date=utcnow().date(),
        )
        unrelated = Employee(
            employee_number="U",
            department_id=department.id,
            first_name="U",
            last_name="U",
            email="u@test",
            job_title="U",
            status="ACTIVE",
            hire_date=utcnow().date(),
        )
        session.add_all([direct, unrelated])
        session.commit()
        assert can_access_employee(
            actor_employee_id=manager.id,
            target_employee_id=direct.id,
            allow_team=True,
            session=session,
        )
        assert not can_access_employee(
            actor_employee_id=manager.id,
            target_employee_id=unrelated.id,
            allow_team=True,
            session=session,
        )
        assert not can_access_employee(
            actor_employee_id=None, target_employee_id=direct.id, allow_team=True, session=session
        )


def test_protected_probe_rejects_absent_client_claims(client: TestClient) -> None:
    assert (
        client.get(
            "/api/v1/__test__/protected", headers={"X-Role": "ADMIN", "X-User-ID": "other"}
        ).status_code
        == 401
    )


def test_password_hashing_parallel_verification_is_safe() -> None:
    password_hash = hash_password(PASSWORD)
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(
            executor.map(lambda _: verify_password(password_hash, PASSWORD)[0], range(4))
        )
    assert results == [True] * 4
