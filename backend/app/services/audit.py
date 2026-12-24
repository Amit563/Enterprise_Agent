from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def write_audit(
    session: Session,
    *,
    action: str,
    outcome: str,
    resource_type: str,
    actor_user_id: str | None = None,
    resource_id: str | None = None,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditLog(
            action=action,
            outcome=outcome,
            resource_type=resource_type,
            actor_user_id=actor_user_id,
            resource_id=resource_id,
            request_id=request_id,
            metadata_redacted=metadata or {},
        )
    )
