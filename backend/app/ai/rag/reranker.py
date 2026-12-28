"""Reranking layer: Jina Neural Reranker (jina-reranker-v3.5) with lightweight local fallback."""
from __future__ import annotations

import re
from uuid import UUID

from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.providers.base_provider import (
    ProviderError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from app.ai.providers.jina_provider import JinaProvider
from app.ai.rag.vector_store import RetrievedChunk
from app.core.logging import get_logger

logger = get_logger("reranker")
_WORD_RE = re.compile(r"[a-zA-Z0-9]+")


def rerank_chunks(query: str, chunks: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
    """Local fallback: blend vector cosine similarity (80%) with query-term overlap (20%)."""
    if len(chunks) <= 1:
        return chunks[:top_k]

    query_terms = {t.lower() for t in _WORD_RE.findall(query) if len(t) > 2}
    if not query_terms:
        return chunks[:top_k]

    def _score(chunk: RetrievedChunk) -> float:
        content_terms = {t.lower() for t in _WORD_RE.findall(chunk.content)}
        overlap = len(query_terms & content_terms) / len(query_terms)
        return (0.8 * chunk.similarity) + (0.2 * overlap)

    return sorted(chunks, key=_score, reverse=True)[:top_k]


async def rerank_chunks_with_jina(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int,
    *,
    jina: JinaProvider | None = None,
    usage_tracker: UsageTracker | None = None,
    user_id: UUID | None = None,
) -> tuple[list[RetrievedChunk], bool]:
    """Rerank bounded pgvector candidates via Jina AI, preserving all chunk metadata.

    Returns ``(ranked_chunks, used_jina_reranker)``. Falls back cleanly to
    ``rerank_chunks()`` when Jina reranking is disabled, unconfigured, rate-limited,
    or unavailable.
    """
    if len(chunks) <= 1:
        return chunks[:top_k], False

    provider = jina or JinaProvider()
    if not provider.reranker_enabled or not provider.is_configured:
        return rerank_chunks(query, chunks, top_k), False

    candidates = chunks[: max(1, provider.reranker_candidate_limit)]
    try:
        res = await provider.rerank(
            query=query,
            documents=[c.content for c in candidates],
            top_n=top_k,
        )
        if usage_tracker is not None:
            await usage_tracker.record(
                provider="jina",
                model=res.model,
                task_type="rag_rerank",
                usage=res.usage,
                user_id=user_id,
            )
        ranked: list[RetrievedChunk] = []
        for item in res.items:
            if 0 <= item.index < len(candidates):
                orig = candidates[item.index]
                # Preserve all source/page/document metadata intact
                ranked.append(
                    RetrievedChunk(
                        chunk_id=orig.chunk_id,
                        document_id=orig.document_id,
                        document_title=orig.document_title,
                        page_number=orig.page_number,
                        content=orig.content,
                        content_hash=orig.content_hash,
                        similarity=orig.similarity,
                        metadata={
                            **orig.metadata,
                            "rerank_score": round(item.relevance_score, 4),
                            "reranker_model": res.model,
                        },
                    )
                )
        if ranked:
            return ranked[:top_k], True
    except (
        ProviderNotConfiguredError,
        ProviderRateLimitError,
        ProviderTimeoutError,
        ProviderError,
        ValueError,
    ) as exc:
        logger.warning(
            "jina_rerank_fallback_used",
            error_category=type(exc).__name__,
            status_code=getattr(exc, "status_code", None),
        )

    return rerank_chunks(query, chunks, top_k), False
