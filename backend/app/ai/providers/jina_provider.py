"""Jina AI provider — 1024-dim Embeddings (jina-embeddings-v5-text-small)
and Neural Reranking (jina-reranker-v3.5).

Licensing Notice:
- Model weights for ``jina-embeddings-v5-text-small`` and ``jina-reranker-v3.5``
  are released under **CC-BY-NC-4.0** (non-commercial for self-hosted weights).
- Commercial production use requires Jina AI's paid managed API terms. A free API
  trial does not automatically grant commercial usage rights.
- Neither model provides document OCR.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.ai.providers.base_provider import (
    ProviderNotConfiguredError,
    ProviderUsage,
    execute_with_retry,
)
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("jina_provider")


@dataclass
class EmbeddingResult:
    embeddings: list[list[float]]
    model: str
    dimension: int
    task: str = "retrieval.passage"
    usage: ProviderUsage = field(default_factory=ProviderUsage)


@dataclass
class RerankItem:
    index: int
    relevance_score: float


@dataclass
class RerankResult:
    items: list[RerankItem]
    model: str
    usage: ProviderUsage = field(default_factory=ProviderUsage)


class JinaProvider:
    """Calls Jina AI ``/v1/embeddings`` and ``/v1/rerank`` with bounded retries."""

    name = "jina"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
        reranker_model: str | None = None,
        reranker_enabled: bool | None = None,
        reranker_candidate_limit: int | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.JINA_API_KEY
        self._base_url = (base_url or settings.JINA_BASE_URL).rstrip("/")
        self._embedding_model = embedding_model or settings.JINA_EMBEDDING_MODEL
        self._embedding_dim = embedding_dim or settings.JINA_EMBEDDING_DIM
        self._reranker_model = reranker_model or settings.JINA_RERANKER_MODEL
        self._reranker_enabled = (
            reranker_enabled
            if reranker_enabled is not None
            else settings.JINA_RERANKER_ENABLED
        )
        self._reranker_candidate_limit = (
            reranker_candidate_limit
            if reranker_candidate_limit is not None
            else settings.JINA_RERANKER_CANDIDATE_LIMIT
        )
        self._timeout = timeout if timeout is not None else min(settings.AI_REQUEST_TIMEOUT_SECONDS, 45.0)
        self._max_retries = max_retries if max_retries is not None else settings.AI_MAX_RETRIES

    @property
    def embedding_model(self) -> str:
        return self._embedding_model

    @property
    def embedding_dim(self) -> int:
        return self._embedding_dim

    @property
    def reranker_model(self) -> str:
        return self._reranker_model

    @property
    def reranker_enabled(self) -> bool:
        return self._reranker_enabled

    @property
    def reranker_candidate_limit(self) -> int:
        return self._reranker_candidate_limit

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def health_status(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "model": self._embedding_model,
            "embedding_model": self._embedding_model,
            "embedding_dim": self._embedding_dim,
            "reranker_model": self._reranker_model,
            "reranker_enabled": self._reranker_enabled,
            "configured": self.is_configured,
            "status": "READY" if self.is_configured else "NOT_CONFIGURED",
            "ocr_supported": False,
            "license_notice": "CC-BY-NC-4.0 weights; commercial use requires Jina AI paid managed API terms.",
        }

    async def embed_texts(
        self,
        texts: list[str],
        *,
        task: str = "retrieval.passage",
        batch_size: int = 32,
    ) -> EmbeddingResult:
        """Generate normalized 1024-dim embeddings via Jina AI in bounded batches."""
        if not texts:
            return EmbeddingResult(
                embeddings=[],
                model=self._embedding_model,
                dimension=self._embedding_dim,
                task=task,
            )
        if not self.is_configured:
            raise ProviderNotConfiguredError(
                self.name,
                "JINA_API_KEY is not configured. Add it to .env to generate embeddings.",
            )

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        all_vectors: list[list[float]] = []
        total_tokens = 0

        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            payload = {
                "model": self._embedding_model,
                "task": task,
                "dimensions": self._embedding_dim,
                "normalized": True,
                "input": batch,
            }

            async def _call(batch_payload: dict[str, Any] = payload) -> dict[str, Any]:
                started = time.perf_counter()
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    res = await client.post(
                        f"{self._base_url}/embeddings",
                        headers=headers,
                        json=batch_payload,
                    )
                    logger.info(
                        "jina_embedding_response",
                        model=self._embedding_model,
                        task=task,
                        status_code=res.status_code,
                        latency_ms=round((time.perf_counter() - started) * 1000, 2),
                    )
                    res.raise_for_status()
                    return dict(res.json())

            data = await execute_with_retry(self.name, _call, max_retries=self._max_retries)
            items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
            for item in items:
                vec = list(item["embedding"])
                if len(vec) != self._embedding_dim:
                    raise ValueError(
                        f"Jina embedding dimension mismatch: expected {self._embedding_dim}, got {len(vec)}."
                    )
                all_vectors.append(vec)
            total_tokens += int((data.get("usage") or {}).get("total_tokens") or 0)

        return EmbeddingResult(
            embeddings=all_vectors,
            model=self._embedding_model,
            dimension=self._embedding_dim,
            task=task,
            usage=ProviderUsage(embedding_tokens=total_tokens),
        )

    async def rerank(
        self,
        query: str,
        documents: list[str],
        *,
        top_n: int,
    ) -> RerankResult:
        """Rank a bounded candidate list by semantic relevance using ``jina-reranker-v3.5``."""
        if not documents:
            return RerankResult(items=[], model=self._reranker_model)
        if not self._reranker_enabled:
            raise ProviderNotConfiguredError(
                self.name,
                "Jina reranker is disabled (JINA_RERANKER_ENABLED=false).",
            )
        if not self.is_configured:
            raise ProviderNotConfiguredError(
                self.name,
                "JINA_API_KEY is not configured. Add it to .env to enable Jina reranking.",
            )

        capped_docs = documents[: max(1, self._reranker_candidate_limit)]
        bounded_top_n = max(1, min(top_n, len(capped_docs)))
        payload = {
            "model": self._reranker_model,
            "query": query,
            "top_n": bounded_top_n,
            "documents": capped_docs,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        async def _call() -> dict[str, Any]:
            started = time.perf_counter()
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                res = await client.post(
                    f"{self._base_url}/rerank",
                    headers=headers,
                    json=payload,
                )
                logger.info(
                    "jina_rerank_response",
                    model=self._reranker_model,
                    status_code=res.status_code,
                    candidates=len(capped_docs),
                    latency_ms=round((time.perf_counter() - started) * 1000, 2),
                )
                res.raise_for_status()
                return dict(res.json())

        data = await execute_with_retry(self.name, _call, max_retries=self._max_retries)
        results: list[RerankItem] = []
        for entry in data.get("results", []):
            idx = entry.get("index")
            score = entry.get("relevance_score")
            if isinstance(idx, int) and 0 <= idx < len(capped_docs):
                results.append(RerankItem(index=idx, relevance_score=float(score or 0.0)))
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        total_tokens = int((data.get("usage") or {}).get("total_tokens") or 0)
        return RerankResult(
            items=results[:bounded_top_n],
            model=self._reranker_model,
            usage=ProviderUsage(input_tokens=total_tokens),
        )
