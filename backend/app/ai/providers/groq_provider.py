"""Groq fast supporting provider — lightweight classification & short auxiliary tasks."""
from __future__ import annotations

from typing import Any

import httpx

from app.ai.providers.base_provider import (
    BaseAIProvider,
    ProviderNotConfiguredError,
    ProviderResponse,
    ProviderUsage,
    execute_with_retry,
)
from app.core.config import settings


class GroqProvider(BaseAIProvider):
    """Calls Groq OpenAI-compatible API using ``llama-3.3-70b-versatile``."""

    name = "groq"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.GROQ_API_KEY
        self._base_url = (base_url or settings.GROQ_BASE_URL).rstrip("/")
        self._model = model or settings.GROQ_MODEL
        self._timeout = timeout if timeout is not None else min(settings.AI_REQUEST_TIMEOUT_SECONDS, 30.0)
        self._max_retries = max_retries if max_retries is not None else settings.AI_MAX_RETRIES

    @property
    def model(self) -> str:
        return self._model

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.1,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> ProviderResponse:
        if not self.is_configured:
            raise ProviderNotConfiguredError(
                self.name,
                "GROQ_API_KEY is not configured. Add it to .env to enable Groq support.",
            )

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        async def _call() -> ProviderResponse:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                res = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                res.raise_for_status()
                data = res.json()
                text = data["choices"][0]["message"]["content"] or ""
                usage_raw = data.get("usage") or {}
                return ProviderResponse(
                    text=text,
                    model=self._model,
                    provider=self.name,
                    usage=ProviderUsage(
                        input_tokens=int(usage_raw.get("prompt_tokens") or 0),
                        output_tokens=int(usage_raw.get("completion_tokens") or 0),
                    ),
                )

        return await execute_with_retry(self.name, _call, max_retries=self._max_retries)
