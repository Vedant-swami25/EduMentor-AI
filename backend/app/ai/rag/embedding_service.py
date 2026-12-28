"""Jina AI 1024-dim EmbeddingService with usage tracking, task modes & budget guards."""
from __future__ import annotations

from uuid import UUID

from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.providers.jina_provider import EmbeddingResult, JinaProvider


class EmbeddingService:
    def __init__(
        self,
        jina: JinaProvider | None = None,
        usage_tracker: UsageTracker | None = None,
    ) -> None:
        self.jina = jina or JinaProvider()
        self.usage_tracker = usage_tracker

    @property
    def model(self) -> str:
        return self.jina.embedding_model

    @property
    def dimension(self) -> int:
        return self.jina.embedding_dim

    async def embed_texts(
        self,
        texts: list[str],
        user_id: UUID | None = None,
        task_type: str = "document_embedding",
        jina_task: str = "retrieval.passage",
    ) -> EmbeddingResult:
        if self.usage_tracker is not None:
            await self.usage_tracker.check_budget()

        result = await self.jina.embed_texts(texts, task=jina_task)

        if self.usage_tracker is not None and texts:
            await self.usage_tracker.record(
                provider="jina",
                model=result.model,
                task_type=task_type,
                usage=result.usage,
                user_id=user_id,
            )
        return result

    async def embed_query(
        self, query: str, user_id: UUID | None = None
    ) -> list[float]:
        result = await self.embed_texts(
            [query],
            user_id=user_id,
            task_type="query_embedding",
            jina_task="retrieval.query",
        )
        return result.embeddings[0]
