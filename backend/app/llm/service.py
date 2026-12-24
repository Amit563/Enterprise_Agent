from __future__ import annotations

import asyncio
import time
from collections import OrderedDict, deque
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from threading import Lock

from app.core.config import Settings
from app.core.logging import get_logger
from app.llm.base import GenerationResult, LlmProvider, ProviderHealth
from app.llm.exceptions import LlmBusyError, LlmDisabledError, LlmRateLimitError
from app.llm.mock_provider import MockProvider
from app.llm.ollama_provider import OllamaProvider

logger = get_logger(__name__)


class UserRateLimiter:
    """Bounded process-local rate limiter for a single backend process."""

    def __init__(self, *, max_requests: int, window_seconds: int, max_entries: int = 1024) -> None:
        self.max_requests = max_requests
        self.window = timedelta(seconds=window_seconds)
        self.max_entries = max_entries
        self.entries: OrderedDict[str, deque[datetime]] = OrderedDict()
        self.lock = Lock()

    def consume(self, user_id: str) -> bool:
        now = datetime.now(UTC)
        with self.lock:
            requests = self.entries.setdefault(user_id, deque())
            self.entries.move_to_end(user_id)
            while requests and requests[0] <= now - self.window:
                requests.popleft()
            if len(requests) >= self.max_requests:
                return False
            requests.append(now)
            while len(self.entries) > self.max_entries:
                self.entries.popitem(last=False)
            return True


class ChatService:
    def __init__(self, settings: Settings, provider: LlmProvider | None = None) -> None:
        self.settings = settings
        self.provider = provider or (
            MockProvider(settings) if settings.llm_provider == "mock" else OllamaProvider(settings)
        )
        self.rate_limiter = UserRateLimiter(
            max_requests=settings.llm_rate_limit_requests,
            window_seconds=settings.llm_rate_limit_window_seconds,
        )
        self._active = False
        self._lock = asyncio.Lock()

    async def status(self) -> ProviderHealth:
        if not self.settings.llm_enabled:
            return ProviderHealth(status="DISABLED", model=self.settings.llm_model)
        if self._active:
            return ProviderHealth(status="BUSY", model=self.settings.llm_model)
        return await self.provider.health_check()

    async def _acquire(self, user_id: str) -> None:
        if not self.settings.llm_enabled:
            raise LlmDisabledError()
        if not self.rate_limiter.consume(user_id):
            raise LlmRateLimitError()
        async with self._lock:
            if self._active:
                raise LlmBusyError()
            self._active = True

    async def _release(self) -> None:
        async with self._lock:
            self._active = False

    async def generate(self, user_id: str, message: str) -> GenerationResult:
        await self._acquire(user_id)
        started = time.perf_counter()
        try:
            result = await self.provider.generate(message)
            self._log("SUCCESS", result.model, len(message), len(result.content), started, result)
            return result
        except Exception as error:
            self._log("FAILED", self.settings.llm_model, len(message), 0, started, error=error)
            raise
        finally:
            await self._release()

    async def stream(self, user_id: str, message: str) -> AsyncIterator[str]:
        await self._acquire(user_id)
        started = time.perf_counter()
        output_length = 0
        try:
            async for token in self.provider.stream(message):
                output_length += len(token)
                yield token
            self._log("SUCCESS", self.settings.llm_model, len(message), output_length, started)
        except asyncio.CancelledError:
            self._log("CANCELLED", self.settings.llm_model, len(message), output_length, started)
            raise
        except Exception as error:
            self._log(
                "FAILED", self.settings.llm_model, len(message), output_length, started, error=error
            )
            raise
        finally:
            await self._release()

    def _log(
        self,
        outcome: str,
        model: str,
        input_length: int,
        output_length: int,
        started: float,
        result: GenerationResult | None = None,
        error: Exception | None = None,
    ) -> None:
        logger.info(
            "llm_generation_completed",
            extra={
                "provider": self.provider.provider_name,
                "model": model,
                "input_length": input_length,
                "output_length": output_length,
                "input_tokens": result.input_tokens if result else None,
                "output_tokens": result.output_tokens if result else None,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                "outcome": outcome,
                "error_type": type(error).__name__ if error else None,
            },
        )