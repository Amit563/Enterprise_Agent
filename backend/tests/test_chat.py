from __future__ import annotations

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.passwords import hash_password
from app.auth.tokens import create_access_token, utcnow
from app.authorization.permissions import Permission, permissions_for_role
from app.core.config import Settings
from app.llm.base import GenerationResult, ProviderHealth
from app.llm.exceptions import (
    LlmBusyError,
    LlmDisabledError,
    LlmTimeoutError,
    LlmUnavailableError,
)
from app.llm.service import ChatService
from app.main import create_app
from app.models import AuthSession, User

PASSWORD = "Phase 6 synthetic password only!"


class FailingProvider:
    provider_name = "test"

    async def generate(self, _: str) -> GenerationResult:
        raise LlmUnavailableError()

    async def stream(self, _: str):
        raise LlmUnavailableError()
        yield ""

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(status="UNAVAILABLE", model="test")

    async def get_model_info(self) -> dict[str, str | int | None]:
        return {"model": "test", "provider": "test", "digest": None}


class TimeoutProvider(FailingProvider):
    async def generate(self, _: str) -> GenerationResult:
        raise LlmTimeoutError()


class BlockingProvider:
    provider_name = "test"

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def generate(self, _: str) -> GenerationResult:
        self.started.set()
        await self.release.wait()
        return GenerationResult(content="complete", model="test")

    async def stream(self, _: str):
        self.started.set()
        await self.release.wait()
        yield "complete"

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(status="AVAILABLE", model="test")

    async def get_model_info(self) -> dict[str, str | int | None]:
        return {"model": "test", "provider": "test", "digest": None}


@pytest.fixture
def chat_settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={
            "auth_enabled": True,
            "auth_jwt_secret": "phase-six-test-secret-that-is-at-least-thirty-two-bytes",
            "llm_enabled": True,
            "llm_provider": "mock",
            "llm_model": "qwen2.5:1.5b",
            "llm_rate_limit_requests": 2,
        }
    )


@pytest.fixture
def chat_client(chat_settings: Settings) -> TestClient:
    with TestClient(create_app(chat_settings)) as client:
        yield client


def user_and_headers(client: TestClient, *, active: bool = True) -> tuple[User, dict[str, str]]:
    with client.app.state.session_factory() as session:
        user = User(
            username=f"chat-{uuid4().hex}",
            password_hash=hash_password(PASSWORD),
            role_code="EMPLOYEE",
            is_active=active,
        )
        session.add(user)
        session.flush()
        session_id = str(uuid4())
        session.add(
            AuthSession(
                session_id=session_id,
                family_id=str(uuid4()),
                user_id=user.id,
                refresh_token_hash=uuid4().hex + uuid4().hex,
                expires_at=utcnow() + timedelta(days=1),
                absolute_expires_at=utcnow() + timedelta(days=1),
            )
        )
        session.commit()
        token = create_access_token(
            client.app.state.settings,
            user_id=user.id,
            session_id=session_id,
            token_version=user.token_version,
        )
    return user, {"Authorization": f"Bearer {token}"}


def test_chat_permission_is_granted_to_existing_roles_only() -> None:
    for role in ("EMPLOYEE", "MANAGER", "HR", "ADMIN"):
        assert Permission.AI_CHAT_USE in permissions_for_role(role)
    assert Permission.AI_CHAT_USE not in permissions_for_role("UNKNOWN")


def test_llm_configuration_rejects_non_loopback_and_non_test_mock(settings: Settings) -> None:
    with pytest.raises(ValueError, match="loopback"):
        Settings(
            app_env=settings.app_env,
            storage_root=settings.storage_root,
            database_url=settings.database_url,
            ollama_base_url="https://example.test",
        )
    with pytest.raises(ValueError, match="APP_ENV=test"):
        Settings(app_env="development", llm_provider="mock")


def test_ai_status_and_generation_require_authenticated_active_session(
    chat_client: TestClient,
) -> None:
    assert chat_client.get("/api/v1/ai/status").status_code == 401
    _, inactive_headers = user_and_headers(chat_client, active=False)
    inactive_response = chat_client.post(
        "/api/v1/chat/generate", json={"message": "hello"}, headers=inactive_headers
    )
    assert inactive_response.status_code == 401

    _, headers = user_and_headers(chat_client)
    status_response = chat_client.get("/api/v1/ai/status", headers=headers)
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "AVAILABLE"
    response = chat_client.post(
        "/api/v1/chat/generate", json={"message": "What is machine learning?"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["response"].startswith("Mock Company AI response:")
    assert response.json()["model"] == "qwen2.5:1.5b"
    assert response.headers["X-Request-ID"]


def test_chat_disabled_validation_stream_and_rate_limit(chat_client: TestClient) -> None:
    _, headers = user_and_headers(chat_client)
    empty = chat_client.post("/api/v1/chat/generate", json={"message": "   "}, headers=headers)
    assert empty.status_code == 422
    oversized = "x" * (chat_client.app.state.settings.llm_max_input_characters + 1)
    oversized_response = chat_client.post(
        "/api/v1/chat/generate", json={"message": oversized}, headers=headers
    )
    assert oversized_response.status_code == 422

    stream = chat_client.post(
        "/api/v1/chat/stream", json={"message": "stream this"}, headers=headers
    )
    assert stream.status_code == 200
    assert "event: start" in stream.text
    assert "event: token" in stream.text
    assert "event: complete" in stream.text

    one = chat_client.post("/api/v1/chat/generate", json={"message": "one"}, headers=headers)
    two = chat_client.post("/api/v1/chat/generate", json={"message": "two"}, headers=headers)
    assert one.status_code == 200
    assert two.status_code == 429


def test_chat_rejects_a_revoked_session(chat_client: TestClient) -> None:
    user, headers = user_and_headers(chat_client)
    with chat_client.app.state.session_factory() as session:
        row = session.query(AuthSession).filter(AuthSession.user_id == user.id).one()
        row.revoked_at = utcnow()
        session.commit()
    response = chat_client.post("/api/v1/chat/generate", json={"message": "hello"}, headers=headers)
    assert response.status_code == 401


def test_disabled_service_and_failure_release_capacity(settings: Settings) -> None:
    disabled = ChatService(settings.model_copy(update={"llm_enabled": False}))
    with pytest.raises(LlmDisabledError):
        asyncio.run(disabled.generate("u", "hello"))

    failing_settings = settings.model_copy(
        update={"app_env": "test", "llm_enabled": True, "llm_provider": "mock"}
    )
    service = ChatService(failing_settings, provider=FailingProvider())
    for _ in range(2):
        with pytest.raises(LlmUnavailableError):
            asyncio.run(service.generate("u", "hello"))
        assert not service._active


def test_timeout_maps_to_safe_gateway_timeout(chat_client: TestClient) -> None:
    chat_client.app.state.chat_service.provider = TimeoutProvider()
    _, headers = user_and_headers(chat_client)

    response = chat_client.post("/api/v1/chat/generate", json={"message": "hello"}, headers=headers)

    assert response.status_code == 504
    assert response.json()["detail"] == "The AI assistant timed out. Please try again later."


def test_concurrent_generation_is_rejected_and_capacity_recovers(settings: Settings) -> None:
    provider = BlockingProvider()
    service = ChatService(
        settings.model_copy(
            update={"app_env": "test", "llm_enabled": True, "llm_provider": "mock"}
        ),
        provider=provider,
    )

    async def verify() -> None:
        first = asyncio.create_task(service.generate("first", "hello"))
        await provider.started.wait()
        with pytest.raises(LlmBusyError):
            await service.generate("second", "hello")
        provider.release.set()
        assert (await first).content == "complete"
        assert not service._active

    asyncio.run(verify())


def test_stream_cancellation_releases_capacity(settings: Settings) -> None:
    provider = BlockingProvider()
    service = ChatService(
        settings.model_copy(
            update={"app_env": "test", "llm_enabled": True, "llm_provider": "mock"}
        ),
        provider=provider,
    )

    async def verify() -> None:
        iterator = service.stream("u", "hello")
        next_token = asyncio.create_task(anext(iterator))
        await provider.started.wait()
        next_token.cancel()
        with pytest.raises(asyncio.CancelledError):
            await next_token
        await iterator.aclose()
        assert not service._active

    asyncio.run(verify())