from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.system import router as system_router
from app.core.config import Settings, get_settings
from app.core.exceptions import (
    http_exception_handler,
    request_validation_exception_handler,
    unhandled_exception_handler,
)
from app.core.logging import configure_logging, get_logger
from app.db.engine import create_database
from app.db.health import DatabaseReadinessError, verify_database_readiness
from app.db.session import create_session_factory
from app.middleware.request_id import RequestIdMiddleware
from app.schemas.system import ApplicationInfo, ReadinessCheck, ReadinessResponse

# ruff: noqa: E501

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("application_starting")
    yield
    logger.info("application_stopping")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the Phase 2 API application without later-phase dependencies."""

    active_settings = settings or get_settings()
    configure_logging(active_settings.log_level)

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        debug=active_settings.debug,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )
    app.state.settings = active_settings
    database = create_database(active_settings)
    app.state.database = database
    app.state.session_factory = create_session_factory(database)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIdMiddleware)

    app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    @app.get("/", response_model=ApplicationInfo, tags=["system"])
    async def root(_: Request) -> ApplicationInfo:
        return ApplicationInfo(
            name=active_settings.app_name,
            version=active_settings.app_version,
        )

    @app.get("/health/live", tags=["health"])
    async def liveness(_: Request) -> dict[str, str]:
        return {"status": "healthy"}

    @app.get("/health/ready", response_model=ReadinessResponse, tags=["health"])
    def readiness(request: Request) -> ReadinessResponse | JSONResponse:
        try:
            verify_database_readiness(request.app.state.database)
        except DatabaseReadinessError:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "not_ready",
                    "checks": {"application": "healthy", "database": "unavailable", "schema": "unknown"},
                    "request_id": getattr(request.state, "request_id", None),
                },
            )
        return ReadinessResponse(checks=ReadinessCheck())

    app.include_router(system_router, prefix=active_settings.api_prefix)
    return app


app = create_app()