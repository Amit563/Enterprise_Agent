from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GenerationResult:
    content: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class ProviderHealth:
    status: str
    model: str
    detail: str | None = None


class LlmProvider(Protocol):
    provider_name: str

    async def generate(self, message: str) -> GenerationResult: ...

    async def stream(self, message: str) -> AsyncIterator[str]: ...

    async def health_check(self) -> ProviderHealth: ...

    async def get_model_info(self) -> dict[str, str | int | None]: ...