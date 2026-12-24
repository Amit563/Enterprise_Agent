from __future__ import annotations

# ruff: noqa: E501, I001

import hashlib
import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.tokens import utcnow
from app.models import IdempotencyRecord


class IdempotencyConflict(ValueError):
    pass


def request_hash(payload: object) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()


def replay_or_create(session: Session, *, actor_user_id: str, endpoint: str, key: str | None, payload: object) -> str | None:
    if not key or not key.strip() or len(key) > 255:
        raise IdempotencyConflict("A valid Idempotency-Key header is required.")
    fingerprint = request_hash(payload)
    record = session.scalar(select(IdempotencyRecord).where(IdempotencyRecord.actor_user_id == actor_user_id, IdempotencyRecord.endpoint == endpoint, IdempotencyRecord.idempotency_key == key))
    if record:
        if record.request_hash != fingerprint:
            raise IdempotencyConflict("Idempotency key was already used with a different request.")
        if record.status == "COMPLETED" and record.response_reference:
            return record.response_reference
        raise IdempotencyConflict("A matching request is already in progress.")
    session.add(IdempotencyRecord(actor_user_id=actor_user_id, endpoint=endpoint, idempotency_key=key, request_hash=fingerprint, status="IN_PROGRESS", expires_at=utcnow() + timedelta(days=1)))
    session.flush()
    return None


def complete(session: Session, *, actor_user_id: str, endpoint: str, key: str, reference: str) -> None:
    record = session.scalar(select(IdempotencyRecord).where(IdempotencyRecord.actor_user_id == actor_user_id, IdempotencyRecord.endpoint == endpoint, IdempotencyRecord.idempotency_key == key))
    if record is not None:
        record.status = "COMPLETED"
        record.response_reference = reference