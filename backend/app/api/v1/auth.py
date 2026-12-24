from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import Principal, get_current_user
from app.auth.rate_limit import LoginRateLimiter
from app.auth.service import (
    AuthenticationError,
    RefreshReuseError,
    authenticate,
    change_password,
    csrf_token,
    logout_session,
    rotate_refresh_token,
)
from app.auth.tokens import create_access_token
from app.authorization.permissions import permissions_for_role
from app.core.config import Settings
from app.db.session import get_db_session
from app.models import User
from app.schemas.auth import (
    AccessTokenResponse,
    AuthenticatedUser,
    ChangePasswordRequest,
    LoginRequest,
    LogoutResponse,
)
from app.services.audit import write_audit

router = APIRouter(prefix="/auth", tags=["authentication"])


def _source(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _enabled(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        )
    return settings


def _user_response(user: User) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=user.id,
        username=user.username,
        role_code=user.role_code,
        permissions=sorted(permission.value for permission in permissions_for_role(user.role_code)),
    )


def _set_refresh(response: Response, request: Request, token: str) -> None:
    settings: Settings = request.app.state.settings
    csrf = csrf_token()
    response.set_cookie(
        settings.auth_cookie_name,
        token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        path=f"{settings.api_prefix}/auth",
    )
    response.set_cookie(
        settings.auth_csrf_cookie_name,
        csrf,
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        path="/",
    )


def _clear_refresh(response: Response, request: Request) -> None:
    settings: Settings = request.app.state.settings
    response.delete_cookie(settings.auth_cookie_name, path=f"{settings.api_prefix}/auth")
    response.delete_cookie(settings.auth_csrf_cookie_name, path="/")


def _csrf(request: Request, session: Session) -> None:
    settings: Settings = request.app.state.settings
    if request.headers.get("X-CSRF-Token") != request.cookies.get(settings.auth_csrf_cookie_name):
        write_audit(
            session,
            action="AUTH_CSRF_DENIED",
            outcome="DENIED",
            resource_type="auth",
            request_id=request.state.request_id,
        )
        session.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token.")


@router.post("/login", response_model=AccessTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_db_session)],
) -> AccessTokenResponse:
    settings = _enabled(request)
    limiter: LoginRateLimiter = request.app.state.login_rate_limiter
    keys = (f"account:{payload.username.casefold()}", f"source:{_source(request)}")
    if limiter.is_limited(*keys):
        write_audit(
            session,
            action="AUTH_RATE_LIMITED",
            outcome="DENIED",
            resource_type="auth",
            request_id=request.state.request_id,
            metadata={"operation": "login"},
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Authentication is temporarily unavailable. Please try again later.",
        )
    try:
        user, refresh, auth_session = authenticate(
            session,
            username=payload.username,
            password=payload.password,
            settings=settings,
            request_id=request.state.request_id,
            source=_source(request),
        )
    except AuthenticationError as error:
        if limiter.failure(*keys):
            write_audit(
                session,
                action="AUTH_RATE_LIMITED",
                outcome="DENIED",
                resource_type="auth",
                request_id=request.state.request_id,
                metadata={"operation": "login"},
            )
            session.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Authentication is temporarily unavailable. Please try again later.",
            ) from error
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password."
        ) from error
    limiter.success(*keys)
    _set_refresh(response, request, refresh)
    return AccessTokenResponse(
        access_token=create_access_token(
            settings,
            user_id=user.id,
            session_id=auth_session.session_id,
            token_version=user.token_version,
        ),
        user=_user_response(user),
    )


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh(
    request: Request, response: Response, session: Annotated[Session, Depends(get_db_session)]
) -> AccessTokenResponse:
    _csrf(request, session)
    settings = _enabled(request)
    limiter: LoginRateLimiter = request.app.state.login_rate_limiter
    key = f"source:{_source(request)}"
    refresh_token = request.cookies.get(settings.auth_cookie_name)
    if refresh_token is None or limiter.is_limited(key):
        write_audit(
            session,
            action="AUTH_RATE_LIMITED" if limiter.is_limited(key) else "AUTH_REFRESH_FAILURE",
            outcome="DENIED",
            resource_type="auth",
            request_id=request.state.request_id,
            metadata={"operation": "refresh"},
        )
        session.commit()
        _clear_refresh(response, request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication session is invalid."
        )
    try:
        user, replacement, auth_session = rotate_refresh_token(
            session,
            token=refresh_token,
            settings=settings,
            request_id=request.state.request_id,
            source=_source(request),
        )
    except (AuthenticationError, RefreshReuseError) as error:
        limiter.failure(key)
        _clear_refresh(response, request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication session is invalid."
        ) from error
    limiter.success(key)
    _set_refresh(response, request, replacement)
    return AccessTokenResponse(
        access_token=create_access_token(
            settings,
            user_id=user.id,
            session_id=auth_session.session_id,
            token_version=user.token_version,
        ),
        user=_user_response(user),
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> LogoutResponse:
    _enabled(request)
    _csrf(request, session)
    logout_session(
        session,
        session_id=principal.session_id,
        user_id=principal.user_id,
        request_id=request.state.request_id,
    )
    _clear_refresh(response, request)
    return LogoutResponse()


@router.get("/me", response_model=AuthenticatedUser)
def me(
    principal: Annotated[Principal, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthenticatedUser:
    user = session.get(User, principal.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required."
        )
    return _user_response(user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def update_password(
    payload: ChangePasswordRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> Response:
    _enabled(request)
    _csrf(request, session)
    user = session.get(User, principal.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required."
        )
    try:
        change_password(
            session,
            user=user,
            current_password=payload.current_password,
            new_password=payload.new_password,
            request_id=request.state.request_id,
        )
    except (AuthenticationError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password change could not be completed.",
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
