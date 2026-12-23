from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_application_initializes(client: TestClient) -> None:
    assert client.app.title == "Company AI"
    assert client.app.version == "0.1.0"


def test_root_returns_application_information(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"name": "Company AI", "version": "0.1.0", "status": "running"}


def test_liveness(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_readiness_reports_database_and_schema_checks(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {
            "application": "healthy",
            "database": "healthy",
            "schema": "current",
        },
    }


def test_readiness_returns_safe_503_when_schema_is_missing(tmp_path) -> None:
    storage_root = tmp_path / "missing-schema-storage"
    settings = Settings(
        app_env="test",
        log_level="WARNING",
        storage_root=storage_root,
        database_url=f"sqlite:///{(storage_root / 'database' / 'missing.db').as_posix()}",
    )
    with TestClient(create_app(settings)) as unavailable_client:
        response = unavailable_client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["checks"] == {
        "application": "healthy",
        "database": "unavailable",
        "schema": "unknown",
    }
    assert "missing.db" not in response.text


def test_api_info(client: TestClient) -> None:
    response = client.get("/api/v1/info")

    assert response.status_code == 200
    assert response.json()["name"] == "Company AI"
    assert response.json()["version"] == "0.1.0"


def test_request_id_is_generated_and_returned(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]


def test_valid_external_request_id_is_preserved(client: TestClient) -> None:
    request_id = str(uuid4())
    response = client.get("/health/live", headers={"X-Request-ID": request_id})

    assert response.headers["X-Request-ID"] == request_id


def test_invalid_external_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "not-a-trusted-id"})

    assert response.headers["X-Request-ID"] != "not-a-trusted-id"


def test_not_found_problem_response_includes_request_id(client: TestClient) -> None:
    response = client.get("/missing")
    payload = response.json()

    assert response.status_code == 404
    assert payload["title"] == "Resource Not Found"
    assert payload["request_id"] == response.headers["X-Request-ID"]


def test_method_not_allowed_uses_problem_response(client: TestClient) -> None:
    response = client.post("/health/live")

    assert response.status_code == 405
    assert response.json()["title"] == "HTTP Error"
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


def test_unexpected_exception_is_safe(client: TestClient) -> None:
    async def raise_unexpected() -> None:
        raise RuntimeError("internal path C:/sensitive should not be returned")

    app: FastAPI = client.app
    app.add_api_route("/__test__/unexpected", raise_unexpected, methods=["GET"])
    safe_client = TestClient(app, raise_server_exceptions=False)
    response = safe_client.get("/__test__/unexpected")

    assert response.status_code == 500
    assert response.json()["detail"] == "An unexpected error occurred."
    assert "sensitive" not in response.text


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/health/live",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_does_not_allow_unconfigured_origin(client: TestClient) -> None:
    response = client.options(
        "/health/live",
        headers={
            "Origin": "http://malicious.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers