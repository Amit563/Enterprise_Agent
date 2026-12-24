from __future__ import annotations

from pydantic import BaseModel, Field


class ChatGenerateRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)


class ChatGenerateResponse(BaseModel):
    response: str
    model: str
    request_id: str
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None


class AiStatusResponse(BaseModel):
    status: str
    provider: str
    model: str
    streaming_enabled: bool