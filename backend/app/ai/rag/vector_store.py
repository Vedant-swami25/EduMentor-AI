"""Dual-mode vector store: Neon pgvector (<=> cosine distance) + SQLite cosine fallback for tests.

Enforces strict student ownership isolation (``user_id`` filter) on every query.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.teaching import TeachingDocument, TeachingDocumentChunk


@dataclass
class RetrievedChunk:
    chunk_id: UUID
    document_id: UUID
    document_title: str
    page_number: int
    content: str
    content_hash: str
    similarity: float
    metadata: dict[str, Any]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorStore:
    """Owner-isolated semantic retrieval over ``teaching_document_chunks``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search(
        self,
        user_id: UUID,
        query_embedding: list[float],
        top_k: int = 6,
        similarity_threshold: float = 0.25,
        document_ids: list[UUID] | None = None,
    ) -> list[RetrievedChunk]:
        bind = self.session.get_bind()
        dialect_name = bind.dialect.name if bind is not None else "sqlite"

        if dialect_name == "postgresql":
            return await self._search_pgvector(
                user_id, query_embedding, top_k, similarity_threshold, document_ids
            )
        return await self._search_python_cosine(
            user_id, query_embedding, top_k, similarity_threshold, document_ids
        )

    async def _search_pgvector(
        self,
        user_id: UUID,
        query_embedding: list[float],
        top_k: int,
        similarity_threshold: float,
        document_ids: list[UUID] | None,
    ) -> list[RetrievedChunk]:
        vec_literal = "[" + ",".join(f"{float(v):.8f}" for v in query_embedding) + "]"
        sql = """
            SELECT
                c.id,
                c.document_id,
                d.title AS document_title,
                c.page_number,
                c.content,
                c.content_hash,
                c.metadata_json,
                1 - (c.embedding <=> CAST(:vec AS vector)) AS similarity
            FROM teaching_document_chunks c
            JOIN teaching_documents d ON d.id = c.document_id
            WHERE c.user_id = :user_id
              AND d.user_id = :user_id
              AND c.embedding IS NOT NULL
        """
        params: dict[str, Any] = {
            "vec": vec_literal,
            "user_id": str(user_id),
            "limit": top_k * 2,
        }
        if document_ids:
            placeholders = ", ".join(f":doc_{i}" for i in range(len(document_ids)))
            sql += f" AND c.document_id IN ({placeholders})"
            for i, did in enumerate(document_ids):
                params[f"doc_{i}"] = str(did)

        sql += " ORDER BY c.embedding <=> CAST(:vec AS vector) LIMIT :limit"

        rows = (await self.session.execute(text(sql), params)).all()
        results: list[RetrievedChunk] = []
        seen_hashes: set[str] = set()
        for row in rows:
            sim = float(row.similarity or 0.0)
            if sim < similarity_threshold or row.content_hash in seen_hashes:
                continue
            seen_hashes.add(row.content_hash)
            results.append(
                RetrievedChunk(
                    chunk_id=UUID(str(row.id)),
                    document_id=UUID(str(row.document_id)),
                    document_title=str(row.document_title),
                    page_number=int(row.page_number),
                    content=str(row.content),
                    content_hash=str(row.content_hash),
                    similarity=round(sim, 4),
                    metadata=dict(row.metadata_json or {}),
                )
            )
            if len(results) >= top_k:
                break
        return results

    async def _search_python_cosine(
        self,
        user_id: UUID,
        query_embedding: list[float],
        top_k: int,
        similarity_threshold: float,
        document_ids: list[UUID] | None,
    ) -> list[RetrievedChunk]:
        stmt = (
            select(TeachingDocumentChunk, TeachingDocument.title)
            .join(TeachingDocument, TeachingDocument.id == TeachingDocumentChunk.document_id)
            .where(
                TeachingDocumentChunk.user_id == user_id,
                TeachingDocument.user_id == user_id,
                TeachingDocumentChunk.embedding.is_not(None),
            )
        )
        if document_ids:
            stmt = stmt.where(TeachingDocumentChunk.document_id.in_(document_ids))

        rows = (await self.session.execute(stmt)).all()
        scored: list[RetrievedChunk] = []
        for chunk, title in rows:
            if not isinstance(chunk.embedding, list):
                continue
            sim = cosine_similarity(query_embedding, chunk.embedding)
            if sim >= similarity_threshold:
                scored.append(
                    RetrievedChunk(
                        chunk_id=chunk.id,
                        document_id=chunk.document_id,
                        document_title=title,
                        page_number=chunk.page_number,
                        content=chunk.content,
                        content_hash=chunk.content_hash,
                        similarity=round(sim, 4),
                        metadata=dict(chunk.metadata_json or {}),
                    )
                )

        scored.sort(key=lambda r: r.similarity, reverse=True)
        deduped: list[RetrievedChunk] = []
        seen_hashes: set[str] = set()
        for item in scored:
            if item.content_hash in seen_hashes:
                continue
            seen_hashes.add(item.content_hash)
            deduped.append(item)
            if len(deduped) >= top_k:
                break
        return deduped
