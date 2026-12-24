from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.tokens import TokenValidationError, as_utc, decode_access_token, utcnow
from app.authorization.permissions import Permission, permissions_for_role
from app.core.config import Settings
from app.db.session import get_db_session
from app.models import AuthSession, User
from app.services.audit import write_audit

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user_id: str
    employee_id: str | None
    session_id: str
    role_code: str
    token_version: int

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_for_role(self.role_code)


def authentication_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[Session, Depends(get_db_session)],
) -> Principal:
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled or credentials is None or credentials.scheme.lower() != "bearer":
        raise authentication_error()
    try:
        payload = decode_access_token(settings, credentials.credentials)
    except TokenValidationError as error:
        raise authentication_error() from error
    user = session.get(User, str(payload["sub"]))
    auth_sessions = session.query(AuthSession).filter(
        AuthSession.session_id == str(payload["sid"]),
        AuthSession.user_id == str(payload["sub"]),
        AuthSession.revoked_at.is_(None),
    )
    session_is_active = any(
        as_utc(item.expires_at) > utcnow() and as_utc(item.absolute_expires_at) > utcnow()
        for item in auth_sessions
    )
    if (
        user is None
        or not user.is_active
        or user.token_version != payload["ver"]
        or not session_is_active
    ):
        raise authentication_error()
    return Principal(
        user_id=user.id,
        employee_id=user.employee.id if user.employee else None,
        session_id=str(payload["sid"]),
        role_code=user.role_code,
        token_version=user.token_version,
    )


def require_permission(permission: Permission):
    def dependency(
        request: Request,
        principal: Annotated[Principal, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_db_session)],
    ) -> Principal:
        if permission not in principal.permissions:
            write_audit(
                session,
                action="AUTHORIZATION_DENIED",
                outcome="DENIED",
                resource_type="authorization",
                actor_user_id=principal.user_id,
                request_id=getattr(request.state, "request_id", None),
                metadata={"permission": permission.value},
            )
            session.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return principal

    return dependency
