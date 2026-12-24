from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.core.config import Settings
from app.llm.base import GenerationResult, ProviderHealth


class MockProvider:
    """Deterministic test-only provider; never selectable outside APP_ENV=test."""

    provider_name = "mock"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def generate(self, message: str) -> GenerationResult:
        if self.settings.llm_test_response_delay_ms:
            await asyncio.sleep(self.settings.llm_test_response_delay_ms / 1000)
        return GenerationResult(
            content=f"Mock Company AI response: {message.strip()}", model=self.settings.llm_model
        )

    async def stream(self, message: str) -> AsyncIterator[str]:
        result = await self.generate(message)
        for token in result.content.split(" "):
            if self.settings.llm_test_response_delay_ms:
                await asyncio.sleep(self.settings.llm_test_response_delay_ms / 1000)
            yield token + " "

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(status="AVAILABLE", model=self.settings.llm_model)

    async def get_model_info(self) -> dict[str, str | int | None]:
        return {
            "model": self.settings.llm_model,
            "provider": self.provider_name,
            "digest": "test-only",
        }