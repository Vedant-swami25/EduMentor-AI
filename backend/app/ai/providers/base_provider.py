"""Provider base contract, typed errors, retry/backoff helper, and JSON extraction."""
from __future__ import annotations

import asyncio
import json
import re
from abc import ABC, abstractmethod
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from typing import Any, TypeVar

import httpx

T = TypeVar("T")


class ProviderError(RuntimeError):
    """Base error for AI provider failures."""

    def __init__(self, provider: str, message: str, status_code: int | None = None) -> None:
        self.provider = provider
        self.status_code = status_code
        super().__init__(f"[{provider}] {message}")


class ProviderNotConfiguredError(ProviderError):
    """Raised when a provider API key is missing (never makes an outbound call)."""


class ProviderRateLimitError(ProviderError):
    """Raised when a provider returns HTTP 429 after retries."""


class ProviderTimeoutError(ProviderError):
    """Raised when a provider call exceeds the configured timeout."""


class UsageBudgetExceededError(RuntimeError):
    """Raised before calling a provider when a configured usage budget is reached."""


@dataclass
class ProviderUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    embedding_tokens: int = 0
    ocr_pages: int = 0


@dataclass
class ProviderResponse:
    text: str
    model: str
    provider: str
    usage: ProviderUsage = field(default_factory=ProviderUsage)
    raw_metadata: dict[str, Any] = field(default_factory=dict)


async def execute_with_retry(
    provider: str,
    operation: Callable[[], Coroutine[Any, Any, T]],
    max_retries: int = 2,
    base_delay: float = 0.5,
) -> T:
    """Execute an async provider HTTP call with exponential backoff and rate-limit handling."""
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await operation()
        except httpx.TimeoutException as exc:
            last_exc = ProviderTimeoutError(provider, "Request timed out.")
            if attempt >= max_retries:
                raise last_exc from exc
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 429:
                retry_after_hdr = exc.response.headers.get("retry-after")
                delay = float(retry_after_hdr) if retry_after_hdr and retry_after_hdr.isdigit() else base_delay * (2**attempt)
                last_exc = ProviderRateLimitError(provider, "Rate limit exceeded (HTTP 429).", status_code=429)
                if attempt >= max_retries:
                    raise last_exc from exc
                await asyncio.sleep(min(delay, 10.0))
                continue
            if code >= 500:
                last_exc = ProviderError(provider, f"Upstream server error (HTTP {code}).", status_code=code)
                if attempt >= max_retries:
                    raise last_exc from exc
            else:
                # 4xx client errors (except 429) are not retried; never log raw body containing secrets
                raise ProviderError(
                    provider, f"Request rejected by provider (HTTP {code}).", status_code=code
                ) from exc
        except httpx.RequestError as exc:
            last_exc = ProviderError(provider, "Network error communicating with provider.")
            if attempt >= max_retries:
                raise last_exc from exc

        await asyncio.sleep(min(base_delay * (2**attempt), 8.0))

    assert last_exc is not None
    raise last_exc


def extract_json_object(text: str) -> dict[str, Any]:
    """Safely extract and parse a JSON object from model output (handles code fences)."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        parsed = json.loads(cleaned[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Model response did not contain a valid JSON object.")


class BaseAIProvider(ABC):
    """Unified provider contract for NVIDIA Nemotron, Mistral, and Groq."""

    name: str

    @property
    @abstractmethod
    def model(self) -> str:
        """Active model identifier."""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """True only when required API credentials are present."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> ProviderResponse:
        """Run a text/chat completion request."""

    def health_status(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "model": self.model,
            "configured": self.is_configured,
            "status": "READY" if self.is_configured else "NOT_CONFIGURED",
        }
