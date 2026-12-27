"""Mistral 1024-dim EmbeddingService with usage tracking & budget guards."""
from __future__ import annotations

from uuid import UUID

from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.providers.mistral_provider import EmbeddingResult, MistralProvider


class EmbeddingService:
    def __init__(
        self,
        mistral: MistralProvider | None = None,
        usage_tracker: UsageTracker | None = None,
    ) -> None:
        self.mistral = mistral or MistralProvider()
        self.usage_tracker = usage_tracker

    @property
    def model(self) -> str:
        return self.mistral.embedding_model

    @property
    def dimension(self) -> int:
        return self.mistral.embedding_dim

    async def embed_texts(
        self,
        texts: list[str],
        user_id: UUID | None = None,
        task_type: str = "document_embedding",
    ) -> EmbeddingResult:
        if self.usage_tracker is not None:
            await self.usage_tracker.check_budget()

        result = await self.mistral.embed_texts(texts)

        if self.usage_tracker is not None and texts:
            await self.usage_tracker.record(
                provider="mistral",
                model=result.model,
                task_type=task_type,
                usage=result.usage,
                user_id=user_id,
            )
        return result

    async def embed_query(
        self, query: str, user_id: UUID | None = None
    ) -> list[float]:
        result = await self.embed_texts([query], user_id=user_id, task_type="query_embedding")
        return result.embeddings[0]
