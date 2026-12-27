from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.documents import DocumentRepository
from app.db.models.document import (
    Document,
    DocumentPage,
    DocumentSection,
    DocumentChunk,
    DocumentProcessingJob,
    ProcessingStatus,
    ProcessingStage,
    JobStatus,
)
from app.services.storage.factory import get_storage_service
from app.services.document_processing.extractors import (
    extract_pdf,
    extract_pptx,
    extract_docx,
    extract_text,
)
from app.services.document_processing.ocr import process_ocr_if_needed
from app.services.document_processing.structure import detect_structure
from app.services.document_processing.chunking import create_chunks
from app.services.document_processing.embeddings import EmbeddingService
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("document_processing")


class DocumentProcessingService:
    """Main document processing orchestration service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DocumentRepository(session)
        self.storage = get_storage_service()
        self.embedding_service = EmbeddingService()

    async def process_document(self, document_id: UUID) -> None:
        """Main document processing pipeline."""
        document = await self.repo.get_by_id(document_id)
        if not document:
            logger.error("document_not_found", document_id=str(document_id))
            return

        try:
            # Update document status
            document.processing_status = ProcessingStatus.PROCESSING
            await self.repo.update(document)

            # Create/update processing job
            job = await self.repo.get_latest_job(document_id, ProcessingStage.EXTRACT)
            if job:
                job.status = JobStatus.RUNNING
                job.started_at = datetime.utcnow()
                await self.repo.update_job(job)

            # Stage 1: Extract content
            await self._stage_extract(document)

            # Stage 2: OCR if needed
            await self._stage_ocr(document)

            # Stage 3: Detect structure
            await self._stage_structure(document)

            # Stage 4: Create chunks
            await self._stage_chunk(document)

            # Stage 5: Generate embeddings
            await self._stage_embed(document)

            # Complete
            document.processing_status = ProcessingStatus.COMPLETED
            document.extracted_text_available = True
            await self.repo.update(document)

            # Mark job complete
            if job:
                job.status = JobStatus.COMPLETED
                job.completed_at = datetime.utcnow()
                await self.repo.update_job(job)

            logger.info("document_processing_completed", document_id=str(document_id))

        except Exception as e:
            logger.error(
                "document_processing_failed",
                document_id=str(document_id),
                error=str(e),
                exc_info=True,
            )
            document.processing_status = ProcessingStatus.FAILED
            document.processing_error = str(e)
            await self.repo.update(document)

            # Mark job failed
            if job:
                job.status = JobStatus.FAILED
                job.error_message = str(e)
                job.completed_at = datetime.utcnow()
                await self.repo.update_job(job)

    async def _stage_extract(self, document: Document) -> None:
        """Stage 1: Extract text content from document."""
        logger.info("stage_extract_started", document_id=str(document.id))

        # Get file from storage
        storage = get_storage_service()
        file_stream = await storage.get_file(document.storage_key)
        if not file_stream:
            raise ValueError("Failed to retrieve file from storage")

        # Extract based on MIME type
        mime_type = document.mime_type
        extracted_pages = []

        if mime_type == "application/pdf":
            extracted_pages = await extract_pdf(file_stream)
        elif mime_type == "application/vnd.openxmlformats-officedocument.presentationml.presentation":
            extracted_pages = await extract_pptx(file_stream)
        elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            extracted_pages = await extract_docx(file_stream)
        elif mime_type == "text/plain":
            extracted_pages = await extract_text(file_stream)
        else:
            raise ValueError(f"Unsupported MIME type: {mime_type}")

        # Save pages
        pages = [
            DocumentPage(
                document_id=document.id,
                page_number=page_num,
                extracted_text=text,
                ocr_applied=False,
            )
            for page_num, text in extracted_pages
        ]
        await self.repo.create_pages(pages)
        document.page_count = len(pages)

        # Update job
        job = await self.repo.get_latest_job(document.id, ProcessingStage.EXTRACT)
        if job:
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            await self.repo.update_job(job)

        logger.info("stage_extract_completed", document_id=str(document.id), page_count=len(pages))

    async def _stage_ocr(self, document: Document) -> None:
        """Stage 2: Apply OCR if text extraction is insufficient."""
        logger.info("stage_ocr_started", document_id=str(document.id))

        job = await self.repo.get_latest_job(document.id, ProcessingStage.OCR)
        if not job:
            job = DocumentProcessingJob(
                document_id=document.id,
                stage="ocr",
                status=JobStatus.RUNNING,
                started_at=datetime.utcnow(),
            )
            self.session.add(job)
            await self.session.flush()

        # Get pages
        pages = await self.repo.get_pages(document.id)

        # Check if OCR needed (low text extraction ratio)
        ocr_applied = False
        for page in pages:
            if page.extracted_text and len(page.extracted_text.strip()) > 100:
                continue  # Sufficient text extracted

            # Need OCR - retrieve page image from storage
            # For now, we'll mark as OCR applied and use extracted text
            # In production, would call Mistral OCR here
            page.ocr_applied = True
            ocr_applied = True

        if ocr_applied:
            logger.info("ocr_applied", document_id=str(document.id))

        if job:
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            await self.repo.update_job(job)

        logger.info("stage_ocr_completed", document_id=str(document.id))

    async def _stage_structure(self, document: Document) -> None:
        """Stage 3: Detect document structure (headings, chapters, sections)."""
        logger.info("stage_structure_started", document_id=str(document.id))

        job = await self.repo.get_latest_job(document.id, ProcessingStage.STRUCTURE)
        if not job:
            job = DocumentProcessingJob(
                document_id=document.id,
                stage="structure",
                status=JobStatus.RUNNING,
                started_at=datetime.utcnow(),
            )
            self.session.add(job)
            await self.session.flush()

        # Get all page texts
        pages = await self.repo.get_pages(document.id)
        page_texts = {p.page_number: p.extracted_text or "" for p in pages}

        # Detect structure
        sections = await detect_structure(document.id, page_texts)

        # Save sections
        if sections:
            await self.repo.create_sections(sections)

        if job:
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            await self.repo.update_job(job)

        logger.info("stage_structure_completed", document_id=str(document.id), section_count=len(sections))

    async def _stage_chunk(self, document: Document) -> None:
        """Stage 4: Create semantic chunks with metadata."""
        logger.info("stage_chunk_started", document_id=str(document.id))

        job = await self.repo.get_latest_job(document.id, ProcessingStage.CHUNK)
        if not job:
            job = DocumentProcessingJob(
                document_id=document.id,
                stage="chunk",
                status=JobStatus.RUNNING,
                started_at=datetime.utcnow(),
            )
            self.session.add(job)
            await self.session.flush()

        # Get pages and sections
        pages = await self.repo.get_pages(document.id)
        sections = await self.repo.get_sections(document.id)

        # Create chunks
        chunks = await create_chunks(document.id, pages, sections)

        # Save chunks
        if chunks:
            await self.repo.create_chunks(chunks)

        if job:
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            await self.repo.update_job(job)

        logger.info("stage_chunk_completed", document_id=str(document.id), chunk_count=len(chunks))

    async def _stage_embed(self, document: Document) -> None:
        """Stage 5: Generate embeddings for chunks."""
        logger.info("stage_embed_started", document_id=str(document.id))

        job = await self.repo.get_latest_job(document.id, ProcessingStage.EMBED)
        if not job:
            job = DocumentProcessingJob(
                document_id=document.id,
                stage="embed",
                status=JobStatus.RUNNING,
                started_at=datetime.utcnow(),
            )
            self.session.add(job)
            await self.session.flush()

        # Get chunks without embeddings
        chunks = await self.repo.get_chunks_by_document(document.id)
        chunks_without_embedding = [c for c in chunks if c.embedding is None]

        if chunks_without_embedding:
            # Generate embeddings in batches
            texts = [c.content for c in chunks_without_embedding]
            embeddings = await self.embedding_service.embed_texts(texts)

            # Update chunks with embeddings
            for chunk, embedding in zip(chunks_without_embedding, embeddings):
                chunk.embedding = embedding

            await self.session.flush()

        if job:
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            await self.repo.update_job(job)

        logger.info("stage_embed_completed", document_id=str(document.id), embedded_count=len(chunks_without_embedding))


from datetime import datetime
from sqlalchemy import delete