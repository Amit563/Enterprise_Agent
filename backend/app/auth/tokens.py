from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from jwt import InvalidTokenError

from app.core.config import Settings


class TokenValidationError(ValueError):
    """Raised for untrusted or expired token input."""


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """Normalize SQLite's timezone-naive DateTime values to UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def refresh_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    settings: Settings, *, user_id: str, session_id: str, token_version: int
) -> str:
    now = utcnow()
    payload = {
        "sub": user_id,
        "sid": session_id,
        "jti": str(uuid4()),
        "ver": token_version,
        "typ": "access",
        "iss": settings.auth_jwt_issuer,
        "aud": settings.auth_jwt_audience,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=settings.auth_access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.auth_jwt_secret, algorithm=settings.auth_jwt_algorithm)


def decode_access_token(settings: Settings, token: str) -> dict[str, object]:
    try:
        payload = jwt.decode(
            token,
            settings.auth_jwt_secret,
            algorithms=[settings.auth_jwt_algorithm],
            audience=settings.auth_jwt_audience,
            issuer=settings.auth_jwt_issuer,
            options={
                "require": ["sub", "sid", "jti", "ver", "typ", "exp", "iat", "nbf", "iss", "aud"]
            },
        )
    except InvalidTokenError as error:
        raise TokenValidationError("Invalid access token.") from error
    if payload.get("typ") != "access" or not isinstance(payload.get("ver"), int):
        raise TokenValidationError("Invalid access token.")
    return payload
