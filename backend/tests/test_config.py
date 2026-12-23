import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_defaults_are_localhost_safe() -> None:
    settings = Settings()

    assert settings.api_host == "127.0.0.1"
    assert settings.api_prefix == "/api/v1"
    assert "*" not in settings.cors_origins


def test_rejects_public_bind_address() -> None:
    with pytest.raises(ValidationError, match="loopback"):
        Settings(api_host="0.0.0.0")


def test_rejects_wildcard_cors() -> None:
    with pytest.raises(ValidationError, match="Wildcard"):
        Settings(cors_origins=["*"])