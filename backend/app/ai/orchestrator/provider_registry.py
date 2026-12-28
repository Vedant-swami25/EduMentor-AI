"""Centralized provider registry exposing health statuses without leaking secrets."""
from __future__ import annotations

from typing import Any

from app.ai.providers.base_provider import BaseAIProvider
from app.ai.providers.groq_provider import GroqProvider
from app.ai.providers.jina_provider import JinaProvider
from app.ai.providers.nvidia_provider import NvidiaProvider


class ProviderRegistry:
    def __init__(
        self,
        nvidia: NvidiaProvider | None = None,
        jina: JinaProvider | None = None,
        groq: GroqProvider | None = None,
    ) -> None:
        self.nvidia = nvidia or NvidiaProvider()
        self.jina = jina or JinaProvider()
        self.groq = groq or GroqProvider()

    def get(self, name: str) -> BaseAIProvider | JinaProvider:
        mapping: dict[str, BaseAIProvider | JinaProvider] = {
            "nvidia": self.nvidia,
            "jina": self.jina,
            "groq": self.groq,
        }
        if name not in mapping:
            raise KeyError(f"Unknown AI provider: '{name}'")
        return mapping[name]

    def get_all_statuses(self) -> dict[str, dict[str, Any]]:
        return {
            "nvidia": self.nvidia.health_status(),
            "jina": self.jina.health_status(),
            "groq": self.groq.health_status(),
        }
