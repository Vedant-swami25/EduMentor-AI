"""Context builder combining student profile + optional RAG context."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rag.citation_service import Citation
from app.ai.rag.retrieval_service import RetrievalService
from app.ai.teaching.teaching_context import TeachingContext, build_teaching_context


class ContextBuilder:
    def __init__(
        self,
        session: AsyncSession,
        retrieval_service: RetrievalService,
    ) -> None:
        self.session = session
        self.retrieval = retrieval_service

    async def build(
        self,
        user_id: UUID,
        language: str,
        query: str | None = None,
        document_ids: list[UUID] | None = None,
        needs_rag: bool = False,
    ) -> tuple[TeachingContext, str, list[Citation], bool]:
        teaching_ctx = await build_teaching_context(self.session, user_id, language=language)
        if not needs_rag or not query:
            return teaching_ctx, "", [], False

        rag_result = await self.retrieval.retrieve(
            user_id=user_id,
            query=query,
            document_ids=document_ids,
        )
        return teaching_ctx, rag_result.context_text, rag_result.citations, rag_result.grounded
