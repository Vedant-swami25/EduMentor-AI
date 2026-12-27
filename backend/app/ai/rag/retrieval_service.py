"""Unified RAG retrieval service (owner-scoped, single/multi-doc, thresholded, cited)."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rag.citation_service import Citation, build_citations_and_context
from app.ai.rag.embedding_service import EmbeddingService
from app.ai.rag.reranker import rerank_chunks
from app.ai.rag.vector_store import VectorStore
from app.core.config import settings
from app.db.repositories.learning_events import LearningEventRepository


@dataclass
class RetrievalResult:
    context_text: str
    citations: list[Citation]
    grounded: bool
    chunk_count: int


class RetrievalService:
    def __init__(
        self,
        session: AsyncSession,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self.session = session
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_store = VectorStore(session)
        self.events = LearningEventRepository(session)

    async def retrieve(
        self,
        user_id: UUID,
        query: str,
        document_ids: list[UUID] | None = None,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
        use_reranker: bool = True,
    ) -> RetrievalResult:
        k = top_k or settings.RAG_TOP_K
        threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.RAG_SIMILARITY_THRESHOLD
        )

        query_vec = await self.embedding_service.embed_query(query, user_id=user_id)
        chunks = await self.vector_store.search(
            user_id=user_id,
            query_embedding=query_vec,
            top_k=k * 2 if use_reranker else k,
            similarity_threshold=threshold,
            document_ids=document_ids,
        )
        if use_reranker and chunks:
            chunks = rerank_chunks(query, chunks, top_k=k)

        context_text, citations = build_citations_and_context(chunks)
        await self.events.record(
            user_id,
            "rag_retrieval_performed",
            {
                "query_length": len(query),
                "document_count": len(document_ids) if document_ids else 0,
                "chunks_returned": len(citations),
                "grounded": len(citations) > 0,
            },
        )
        return RetrievalResult(
            context_text=context_text,
            citations=citations,
            grounded=len(citations) > 0,
            chunk_count=len(citations),
        )
