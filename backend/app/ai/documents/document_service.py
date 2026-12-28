"""High-level DocumentService coordinating Phase 1 FileService and Phase 2 DocumentProcessor."""
from __future__ import annotations

import hashlib
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.documents.document_processor import DocumentProcessor
from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.db.models.stored_file import StoredFile
from app.db.models.teaching import (
    TeachingDocument,
    TeachingDocumentChunk,
    TeachingDocumentSection,
)
from app.db.repositories.learning_events import LearningEventRepository
from app.services.storage.file_service import FileNotFoundError_, FileService


class DocumentService:
    """Owner-isolated document upload, duplicate detection, structure, reprocess & delete."""

    def __init__(
        self,
        session: AsyncSession,
        file_service: FileService | None = None,
        registry: ProviderRegistry | None = None,
    ) -> None:
        self.session = session
        self.file_service = file_service or FileService(session)
        self.registry = registry or ProviderRegistry()
        self.processor = DocumentProcessor(
            session, file_service=self.file_service, registry=self.registry
        )
        self.events = LearningEventRepository(session)

    async def upload_and_process(
        self,
        user_id: UUID,
        filename: str,
        content_type: str | None,
        content: bytes,
        title: str | None = None,
        auto_process: bool = True,
    ) -> tuple[TeachingDocument, StoredFile, bool]:
        """Upload file to ``D:\\EduMentorAI`` via Phase 1 ``FileService`` and process it.

        Returns ``(teaching_document, stored_file, is_duplicate)``.
        """
        content_hash = hashlib.sha256(content).hexdigest()
        existing = await self.session.execute(
            select(TeachingDocument).where(
                TeachingDocument.user_id == user_id,
                TeachingDocument.content_hash == content_hash,
            )
        )
        dup_doc = existing.scalar_one_or_none()
        if dup_doc is not None:
            try:
                stored = await self.file_service.get_metadata(user_id, dup_doc.stored_file_id)
                return dup_doc, stored, True
            except FileNotFoundError_:
                # Prior backing stored_file was deleted/missing; clean stale pointer and re-upload
                await self.session.delete(dup_doc)
                await self.session.flush()

        stored_file = await self.file_service.save_upload(
            user_id=user_id,
            filename=filename,
            content_type=content_type,
            content=content,
        )

        document = TeachingDocument(
            user_id=user_id,
            stored_file_id=stored_file.id,
            title=(title or stored_file.original_filename)[:500],
            content_hash=content_hash,
            mime_type=stored_file.mime_type,
            status="queued",
        )
        self.session.add(document)
        await self.session.flush()
        await self.session.refresh(document)

        await self.events.record(
            user_id,
            "document_uploaded",
            {
                "document_id": str(document.id),
                "stored_file_id": str(stored_file.id),
                "filename": stored_file.original_filename,
            },
        )

        if auto_process:
            document = await self.processor.process(document, stored_file)
        return document, stored_file, False

    async def list_documents(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[TeachingDocument], int]:
        total_res = await self.session.execute(
            select(func.count(TeachingDocument.id)).where(TeachingDocument.user_id == user_id)
        )
        total = int(total_res.scalar_one())
        result = await self.session.execute(
            select(TeachingDocument)
            .where(TeachingDocument.user_id == user_id)
            .order_by(TeachingDocument.created_at.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(result.scalars().all()), total

    async def get_document(self, user_id: UUID, document_id: UUID) -> TeachingDocument | None:
        result = await self.session.execute(
            select(TeachingDocument).where(
                TeachingDocument.id == document_id,
                TeachingDocument.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_sections(
        self, user_id: UUID, document_id: UUID
    ) -> list[TeachingDocumentSection]:
        doc = await self.get_document(user_id, document_id)
        if doc is None:
            return []
        result = await self.session.execute(
            select(TeachingDocumentSection)
            .where(TeachingDocumentSection.document_id == doc.id)
            .order_by(TeachingDocumentSection.order_idx)
        )
        return list(result.scalars().all())

    async def get_chunk_count(self, document_id: UUID) -> tuple[int, int]:
        total_res = await self.session.execute(
            select(func.count(TeachingDocumentChunk.id)).where(
                TeachingDocumentChunk.document_id == document_id
            )
        )
        embedded_res = await self.session.execute(
            select(func.count(TeachingDocumentChunk.id)).where(
                TeachingDocumentChunk.document_id == document_id,
                TeachingDocumentChunk.embedding.is_not(None),
            )
        )
        return int(total_res.scalar_one()), int(embedded_res.scalar_one())

    async def retry_processing(
        self, user_id: UUID, document_id: UUID
    ) -> TeachingDocument | None:
        doc = await self.get_document(user_id, document_id)
        if doc is None:
            return None
        stored_file = await self.file_service.get_metadata(user_id, doc.stored_file_id)
        return await self.processor.process(doc, stored_file)

    async def delete_document(self, user_id: UUID, document_id: UUID) -> bool:
        doc = await self.get_document(user_id, document_id)
        if doc is None:
            return False
        stored_file_id = doc.stored_file_id
        # Clean extracted text artifact if present
        if doc.extracted_artifact_key:
            await self.file_service.storage.delete_file(doc.extracted_artifact_key)
        await self.session.delete(doc)
        await self.session.flush()
        # Remove original file from D:\EduMentorAI and mark stored_files deleted
        await self.file_service.delete_file(user_id, stored_file_id)
        return True
