"""Centralized provider registry exposing health statuses without leaking secrets."""
from __future__ import annotations

from typing import Any

from app.ai.providers.base_provider import BaseAIProvider
from app.ai.providers.groq_provider import GroqProvider
from app.ai.providers.mistral_provider import MistralProvider
from app.ai.providers.nvidia_provider import NvidiaProvider


class ProviderRegistry:
    def __init__(
        self,
        nvidia: NvidiaProvider | None = None,
        mistral: MistralProvider | None = None,
        groq: GroqProvider | None = None,
    ) -> None:
        self.nvidia = nvidia or NvidiaProvider()
        self.mistral = mistral or MistralProvider()
        self.groq = groq or GroqProvider()

    def get(self, name: str) -> BaseAIProvider:
        mapping: dict[str, BaseAIProvider] = {
            "nvidia": self.nvidia,
            "mistral": self.mistral,
            "groq": self.groq,
        }
        if name not in mapping:
            raise KeyError(f"Unknown AI provider: '{name}'")
        return mapping[name]

    def get_all_statuses(self) -> dict[str, dict[str, Any]]:
        return {
            "nvidia": self.nvidia.health_status(),
            "mistral": self.mistral.health_status(),
            "groq": self.groq.health_status(),
        }
