from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def get_request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def problem_response(
    *,
    request: Request,
    status_code: int,
    title: str,
    detail: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status_code,
        "detail": detail,
        "request_id": get_request_id(request),
    }
    return JSONResponse(status_code=status_code, content=payload, headers=headers)


async def request_validation_exception_handler(
    request: Request, _: RequestValidationError
) -> JSONResponse:
    return problem_response(
        request=request,
        status_code=422,
        title="Validation Error",
        detail="Invalid request parameters.",
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    title = "Resource Not Found" if exc.status_code == 404 else "HTTP Error"
    detail = "The requested resource was not found." if exc.status_code == 404 else str(exc.detail)
    return problem_response(
        request=request,
        status_code=exc.status_code,
        title=title,
        detail=detail,
        headers=exc.headers,
    )


async def fastapi_http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return await http_exception_handler(request, exc)


async def unhandled_exception_handler(request: Request, _: Exception) -> JSONResponse:
    return problem_response(
        request=request,
        status_code=500,
        title="Internal Server Error",
        detail="An unexpected error occurred.",
    )