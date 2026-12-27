"""Lightweight lexical-plus-vector reranker (no extra paid API call required)."""
from __future__ import annotations

import re

from app.ai.rag.vector_store import RetrievedChunk

_WORD_RE = re.compile(r"[a-zA-Z0-9]+")


def rerank_chunks(query: str, chunks: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
    """Blend vector cosine similarity (80%) with query-term overlap (20%)."""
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
