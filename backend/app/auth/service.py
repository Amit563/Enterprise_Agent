from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password, verify_dummy_password, verify_password
from app.auth.tokens import as_utc, new_refresh_token, refresh_token_hash, utcnow
from app.core.config import Settings
from app.models import AuthSession, User
from app.services.audit import write_audit


class AuthenticationError(ValueError):
    pass


class RefreshReuseError(AuthenticationError):
    pass


def source_fingerprint(source: str | None) -> str | None:
    return hashlib.sha256(source.encode("utf-8")).hexdigest() if source else None


def _revoke_family(session: Session, family_id: str) -> None:
    now = utcnow()
    session.execute(
        update(AuthSession)
        .where(AuthSession.family_id == family_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now, updated_at=now)
    )


def revoke_user_sessions(session: Session, user_id: str) -> None:
    now = utcnow()
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now, updated_at=now)
    )


def deactivate_user(session: Session, *, user: User, request_id: str | None) -> None:
    if user.role_code == "ADMIN" and user.is_active:
        active_admins = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role_code == "ADMIN", User.is_active.is_(True))
        )
        if active_admins <= 1:
            raise ValueError("The last active administrator cannot be deactivated.")
    user.is_active = False
    user.token_version += 1
    revoke_user_sessions(session, user.id)
    write_audit(
        session,
        action="AUTH_ACCOUNT_DEACTIVATED",
        outcome="SUCCESS",
        resource_type="user",
        resource_id=user.id,
        request_id=request_id,
    )
    session.commit()


def change_role(session: Session, *, user: User, role_code: str, request_id: str | None) -> None:
    if role_code not in {"EMPLOYEE", "MANAGER", "HR", "ADMIN"}:
        raise ValueError("Role is invalid.")
    if user.role_code == "ADMIN" and role_code != "ADMIN" and user.is_active:
        active_admins = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role_code == "ADMIN", User.is_active.is_(True))
        )
        if active_admins <= 1:
            raise ValueError("The last active administrator role cannot be removed.")
    user.role_code = role_code
    user.token_version += 1
    revoke_user_sessions(session, user.id)
    write_audit(
        session,
        action="AUTH_ROLE_CHANGED",
        outcome="SUCCESS",
        resource_type="user",
        resource_id=user.id,
        request_id=request_id,
    )
    session.commit()


def create_session(
    session: Session, *, user: User, settings: Settings, source: str | None
) -> tuple[str, AuthSession]:
    now = utcnow()
    session_id = str(uuid4())
    refresh_token = new_refresh_token()
    auth_session = AuthSession(
        session_id=session_id,
        family_id=str(uuid4()),
        user_id=user.id,
        refresh_token_hash=refresh_token_hash(refresh_token),
        expires_at=now + timedelta(days=settings.auth_refresh_token_expire_days),
        absolute_expires_at=now + timedelta(days=settings.auth_session_absolute_days),
        source_fingerprint=source_fingerprint(source),
    )
    if auth_session.expires_at > auth_session.absolute_expires_at:
        auth_session.expires_at = auth_session.absolute_expires_at
    session.add(auth_session)
    session.flush()
    return refresh_token, auth_session


def authenticate(
    session: Session,
    *,
    username: str,
    password: str,
    settings: Settings,
    request_id: str | None,
    source: str | None,
) -> tuple[User, str, AuthSession]:
    user = session.scalar(select(User).where(User.username == username))
    if user is None or user.password_hash is None:
        verify_dummy_password(password)
        write_audit(
            session,
            action="AUTH_LOGIN_FAILURE",
            outcome="DENIED",
            resource_type="auth",
            request_id=request_id,
            metadata={"reason": "invalid_credentials"},
        )
        session.commit()
        raise AuthenticationError("Invalid username or password.")
    valid, needs_rehash = verify_password(user.password_hash, password)
    if not valid or not user.is_active:
        write_audit(
            session,
            action="AUTH_LOGIN_FAILURE",
            outcome="DENIED",
            resource_type="auth",
            actor_user_id=user.id,
            request_id=request_id,
            metadata={"reason": "invalid_credentials"},
        )
        session.commit()
        raise AuthenticationError("Invalid username or password.")
    if needs_rehash:
        user.password_hash = hash_password(password)
    refresh_token, auth_session = create_session(
        session, user=user, settings=settings, source=source
    )
    write_audit(
        session,
        action="AUTH_LOGIN_SUCCESS",
        outcome="SUCCESS",
        resource_type="auth_session",
        actor_user_id=user.id,
        resource_id=auth_session.session_id,
        request_id=request_id,
    )
    session.commit()
    return user, refresh_token, auth_session


def rotate_refresh_token(
    session: Session, *, token: str, settings: Settings, request_id: str | None, source: str | None
) -> tuple[User, str, AuthSession]:
    now = utcnow()
    predecessor = session.scalar(
        select(AuthSession).where(AuthSession.refresh_token_hash == refresh_token_hash(token))
    )
    if predecessor is None:
        write_audit(
            session,
            action="AUTH_REFRESH_FAILURE",
            outcome="DENIED",
            resource_type="auth",
            request_id=request_id,
            metadata={"reason": "invalid_refresh"},
        )
        session.commit()
        raise AuthenticationError("Authentication session is invalid.")
    if predecessor.replaced_by_session_id is not None:
        _revoke_family(session, predecessor.family_id)
        write_audit(
            session,
            action="AUTH_TOKEN_REUSE_DETECTED",
            outcome="DENIED",
            resource_type="auth_session",
            actor_user_id=predecessor.user_id,
            resource_id=predecessor.session_id,
            request_id=request_id,
        )
        session.commit()
        raise RefreshReuseError("Authentication session is invalid.")
    user = session.get(User, predecessor.user_id)
    if (
        user is None
        or not user.is_active
        or predecessor.revoked_at is not None
        or as_utc(predecessor.expires_at) <= now
        or as_utc(predecessor.absolute_expires_at) <= now
    ):
        _revoke_family(session, predecessor.family_id)
        write_audit(
            session,
            action="AUTH_REFRESH_FAILURE",
            outcome="DENIED",
            resource_type="auth_session",
            actor_user_id=predecessor.user_id,
            resource_id=predecessor.session_id,
            request_id=request_id,
            metadata={"reason": "expired_or_revoked"},
        )
        session.commit()
        raise AuthenticationError("Authentication session is invalid.")
    successor_token = new_refresh_token()
    successor = AuthSession(
        session_id=predecessor.session_id,
        family_id=predecessor.family_id,
        user_id=user.id,
        refresh_token_hash=refresh_token_hash(successor_token),
        parent_session_id=predecessor.id,
        expires_at=min(
            now + timedelta(days=settings.auth_refresh_token_expire_days),
            as_utc(predecessor.absolute_expires_at),
        ),
        absolute_expires_at=as_utc(predecessor.absolute_expires_at),
        source_fingerprint=source_fingerprint(source),
    )
    session.add(successor)
    session.flush()
    changed = session.execute(
        update(AuthSession)
        .where(
            AuthSession.id == predecessor.id,
            AuthSession.version == predecessor.version,
            AuthSession.replaced_by_session_id.is_(None),
            AuthSession.revoked_at.is_(None),
        )
        .values(
            replaced_by_session_id=successor.id,
            last_used_at=now,
            version=predecessor.version + 1,
            updated_at=now,
        )
    ).rowcount
    if changed != 1:
        session.rollback()
        raise AuthenticationError("Authentication session is invalid.")
    write_audit(
        session,
        action="AUTH_REFRESH_SUCCESS",
        outcome="SUCCESS",
        resource_type="auth_session",
        actor_user_id=user.id,
        resource_id=predecessor.session_id,
        request_id=request_id,
    )
    session.commit()
    return user, successor_token, successor


def logout_session(
    session: Session, *, session_id: str, user_id: str, request_id: str | None
) -> None:
    now = utcnow()
    session.execute(
        update(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            AuthSession.session_id == session_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=now, updated_at=now)
    )
    write_audit(
        session,
        action="AUTH_LOGOUT",
        outcome="SUCCESS",
        resource_type="auth_session",
        actor_user_id=user_id,
        resource_id=session_id,
        request_id=request_id,
    )
    session.commit()


def change_password(
    session: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
    request_id: str | None,
) -> None:
    if user.password_hash is None:
        raise AuthenticationError("Current password is invalid.")
    valid, _ = verify_password(user.password_hash, current_password)
    if not valid:
        raise AuthenticationError("Current password is invalid.")
    valid_new, _ = verify_password(user.password_hash, new_password)
    if valid_new:
        raise ValueError("New password must differ from the current password.")
    user.password_hash = hash_password(new_password)
    user.token_version += 1
    revoke_user_sessions(session, user.id)
    write_audit(
        session,
        action="AUTH_PASSWORD_CHANGED",
        outcome="SUCCESS",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=user.id,
        request_id=request_id,
    )
    session.commit()


def cleanup_expired_sessions(session: Session) -> int:
    """Remove only fully expired families after retaining rotated rows for reuse detection."""
    now = utcnow()
    expired_ids = select(AuthSession.id).where(AuthSession.absolute_expires_at < now)
    session.execute(
        update(AuthSession)
        .where(AuthSession.parent_session_id.in_(expired_ids))
        .values(parent_session_id=None, replaced_by_session_id=None)
    )
    session.execute(
        update(AuthSession)
        .where(AuthSession.id.in_(expired_ids))
        .values(parent_session_id=None, replaced_by_session_id=None)
    )
    result = (
        session.query(AuthSession)
        .filter(AuthSession.absolute_expires_at < now)
        .delete(synchronize_session=False)
    )
    session.commit()
    return int(result)


def csrf_token() -> str:
    return secrets.token_urlsafe(32)
