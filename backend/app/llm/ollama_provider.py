from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from app.core.config import Settings
from app.llm.base import GenerationResult, ProviderHealth
from app.llm.exceptions import LlmModelMissingError, LlmTimeoutError, LlmUnavailableError

SYSTEM_INSTRUCTION = (
    "You are Company AI, an internal enterprise assistant. Provide clear and concise answers. "
    "You currently do not have access to company policies, employee records, salaries, "
    "leave balances "
    "or IT systems. Do not claim access to information or actions that are unavailable."
)


def _content(value: Any) -> str:
    content = getattr(value, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            str(part.get("text", "")) if isinstance(part, dict) else str(part) for part in content
        )
    return str(content)


class OllamaProvider:
    provider_name = "ollama"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = ChatOllama(
            model=settings.llm_model,
            base_url=settings.ollama_base_url,
            temperature=settings.llm_temperature,
            num_ctx=settings.llm_context_window,
            num_predict=settings.llm_max_output_tokens,
            top_p=settings.llm_top_p,
            keep_alive=settings.llm_keep_alive,
        )

    def _messages(self, message: str) -> list[SystemMessage | HumanMessage]:
        return [SystemMessage(content=SYSTEM_INSTRUCTION), HumanMessage(content=message)]

    async def generate(self, message: str) -> GenerationResult:
        try:
            response = await asyncio.wait_for(
                self.llm.ainvoke(self._messages(message)), timeout=self.settings.llm_timeout_seconds
            )
        except TimeoutError as error:
            raise LlmTimeoutError from error
        except Exception as error:
            raise _map_error(error) from error
        metadata = getattr(response, "usage_metadata", None) or {}
        return GenerationResult(
            content=_content(response),
            model=self.settings.llm_model,
            input_tokens=metadata.get("input_tokens"),
            output_tokens=metadata.get("output_tokens"),
        )

    async def stream(self, message: str) -> AsyncIterator[str]:
        try:
            async with asyncio.timeout(self.settings.llm_timeout_seconds):
                async for chunk in self.llm.astream(self._messages(message)):
                    content = _content(chunk)
                    if content:
                        yield content
        except TimeoutError as error:
            raise LlmTimeoutError from error
        except asyncio.CancelledError:
            raise
        except Exception as error:
            raise _map_error(error) from error

    async def health_check(self) -> ProviderHealth:
        try:
            async with httpx.AsyncClient(
                base_url=self.settings.ollama_base_url, timeout=2.0
            ) as client:
                response = await client.get("/api/tags")
                response.raise_for_status()
                names = {item.get("name") for item in response.json().get("models", [])}
        except Exception:
            return ProviderHealth(status="UNAVAILABLE", model=self.settings.llm_model)
        if self.settings.llm_model not in names:
            return ProviderHealth(status="MODEL_MISSING", model=self.settings.llm_model)
        return ProviderHealth(status="AVAILABLE", model=self.settings.llm_model)

    async def get_model_info(self) -> dict[str, str | int | None]:
        return {"model": self.settings.llm_model, "provider": self.provider_name, "digest": None}


def _map_error(error: Exception) -> LlmUnavailableError | LlmModelMissingError:
    message = str(error).lower()
    if "not found" in message or "model" in message and "missing" in message:
        return LlmModelMissingError()
    return LlmUnavailableError()