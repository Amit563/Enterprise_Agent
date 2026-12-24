from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.auth.dependencies import Principal, require_permission
from app.authorization.permissions import Permission
from app.llm.exceptions import (
    LlmBusyError,
    LlmDisabledError,
    LlmModelMissingError,
    LlmRateLimitError,
    LlmTimeoutError,
)
from app.llm.service import ChatService
from app.schemas.chat import AiStatusResponse, ChatGenerateRequest, ChatGenerateResponse

router = APIRouter(tags=["ai"])
Current = Annotated[Principal, Depends(require_permission(Permission.AI_CHAT_USE))]


def _service(request: Request) -> ChatService:
    return request.app.state.chat_service


def _error(error: Exception) -> HTTPException:
    if isinstance(error, LlmDisabledError):
        return HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The AI assistant is disabled."
        )
    if isinstance(error, LlmBusyError):
        return HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "The AI assistant is busy. Please try again shortly.",
        )
    if isinstance(error, LlmRateLimitError):
        return HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "AI request limit reached. Please try again later.",
        )
    if isinstance(error, LlmTimeoutError):
        return HTTPException(
            status.HTTP_504_GATEWAY_TIMEOUT,
            "The AI assistant timed out. Please try again later.",
        )
    if isinstance(error, LlmModelMissingError):
        return HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The configured AI model is unavailable.",
        )
    return HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "The AI assistant is temporarily unavailable. Please try again later.",
    )


def _event(name: str, payload: dict[str, object]) -> bytes:
    return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


@router.get("/ai/status", response_model=AiStatusResponse)
async def ai_status(request: Request, _: Current) -> AiStatusResponse:
    service = _service(request)
    health = await service.status()
    return AiStatusResponse(
        status=health.status,
        provider=service.provider.provider_name,
        model=health.model,
        streaming_enabled=service.settings.llm_streaming_enabled,
    )


@router.post("/chat/generate", response_model=ChatGenerateResponse)
async def generate(
    payload: ChatGenerateRequest, request: Request, principal: Current
) -> ChatGenerateResponse:
    message = payload.message.strip()
    service = _service(request)
    if not message:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The message must not be empty.")
    if len(message) > service.settings.llm_max_input_characters:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The message exceeds the AI input limit."
        )
    started = time.perf_counter()
    try:
        result = await service.generate(principal.user_id, message)
    except Exception as error:
        raise _error(error) from error
    return ChatGenerateResponse(
        response=result.content,
        model=result.model,
        request_id=request.state.request_id,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )


@router.post("/chat/stream")
async def stream(
    payload: ChatGenerateRequest, request: Request, principal: Current
) -> StreamingResponse:
    service = _service(request)
    message = payload.message.strip()
    if not message:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The message must not be empty.")
    if not service.settings.llm_streaming_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI streaming is disabled.")
    if len(message) > service.settings.llm_max_input_characters:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The message exceeds the AI input limit."
        )

    async def events() -> AsyncIterator[bytes]:
        try:
            iterator = service.stream(principal.user_id, message)
            yield _event(
                "start",
                {"request_id": request.state.request_id, "model": service.settings.llm_model},
            )
            async for token in iterator:
                if await request.is_disconnected():
                    await iterator.aclose()
                    return
                yield _event("token", {"text": token})
            yield _event(
                "complete",
                {"request_id": request.state.request_id, "model": service.settings.llm_model},
            )
        except Exception as error:
            safe = _error(error)
            yield _event(
                "error", {"detail": str(safe.detail), "request_id": request.state.request_id}
            )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )