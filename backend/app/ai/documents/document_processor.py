"""Document processing pipeline using existing StorageService (D:\\EduMentorAI) and honest OCR."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.documents.document_chunker import chunk_document
from app.ai.documents.document_classifier import DocumentClassifier
from app.ai.documents.document_parser import ExtractedPage, parse_document_locally
from app.ai.documents.document_structure import detect_document_structure
from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.providers.base_provider import ProviderNotConfiguredError, UsageBudgetExceededError
from app.ai.rag.embedding_service import EmbeddingService
from app.core.logging import get_logger
from app.db.models.stored_file import StoredFile
from app.db.models.teaching import (
    TeachingDocument,
    TeachingDocumentChunk,
    TeachingDocumentPage,
    TeachingDocumentSection,
)
from app.db.repositories.learning_events import LearningEventRepository
from app.services.storage.file_service import FileService

logger = get_logger("document_processor")


class DocumentProcessor:
    """Runs the 6-stage honest document pipeline:

    1. Read binary from Phase 1 ``StorageService`` (``D:\\EduMentorAI``).
    2. Local text/table extraction FIRST.
    3. Scanned-page classification -> invoke Mistral OCR 4.1 ONLY if enabled,
       configured, and within usage budget. Otherwise set status ``ocr_required``.
    4. Normalize & save extracted text artifact to ``D:\\EduMentorAI\\processing\\extracted_text``.
    5. Structure detection (chapters, sections, topics, definitions, examples, formulas).
    6. Semantic/structural chunking + deduplication + 1024-dim ``mistral-embed`` vectors.
    """

    def __init__(
        self,
        session: AsyncSession,
        file_service: FileService | None = None,
        registry: ProviderRegistry | None = None,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self.session = session
        self.file_service = file_service or FileService(session)
        self.registry = registry or ProviderRegistry()
        self.usage_tracker = UsageTracker(session)
        self.embedding_service = embedding_service or EmbeddingService(
            mistral=self.registry.mistral, usage_tracker=self.usage_tracker
        )
        self.classifier = DocumentClassifier()
        self.events = LearningEventRepository(session)

    async def process(self, document: TeachingDocument, stored_file: StoredFile) -> TeachingDocument:
        """Process (or reprocess) a document cleanly without creating duplicate chunks."""
        document.status = "processing"
        document.error_message = None
        await self.session.flush()

        # Clear previous derived records on reprocess (never touches original D: binary!)
        await self.session.execute(
            delete(TeachingDocumentChunk).where(TeachingDocumentChunk.document_id == document.id)
        )
        await self.session.execute(
            delete(TeachingDocumentSection).where(TeachingDocumentSection.document_id == document.id)
        )
        await self.session.execute(
            delete(TeachingDocumentPage).where(TeachingDocumentPage.document_id == document.id)
        )
        await self.session.flush()

        try:
            # 1. Read original file from D:\EduMentorAI via StorageService
            stream = await self.file_service.storage.get_file(stored_file.storage_key)
            if stream is None:
                raise ValueError("Source file is missing from storage.")
            try:
                raw_bytes = stream.read()
            finally:
                stream.close()

            # 2. Local extraction first
            pages = parse_document_locally(
                raw_bytes, stored_file.mime_type, stored_file.original_filename
            )
            document.page_count = len(pages)

            # 3. Classify scanned vs text pages
            classification = self.classifier.classify(pages)
            document.ocr_required = classification.ocr_required

            if classification.ocr_required:
                ocr_ok, ocr_note = await self._attempt_ocr(
                    document, stored_file, raw_bytes, pages, len(classification.pages_needing_ocr)
                )
                if not ocr_ok:
                    # Save partial local pages honestly & stop at ocr_required
                    await self._persist_pages(document.id, pages, classification)
                    document.status = "ocr_required"
                    document.error_message = ocr_note
                    await self.file_service.repo.update_status(
                        stored_file, processing_status="ocr_required"
                    )
                    await self.session.flush()
                    await self.events.record(
                        document.user_id,
                        "document_ocr_required",
                        {"document_id": str(document.id), "reason": ocr_note},
                    )
                    return document

            # Re-classify after OCR (if applied)
            final_class = self.classifier.classify(pages)
            await self._persist_pages(document.id, pages, final_class)

            # 4. Save normalized extracted JSON artifact under D:\EduMentorAI\processing\extracted_text\
            artifact_payload = json.dumps(
                {
                    "document_id": str(document.id),
                    "pages": [
                        {
                            "page_number": p.page_number,
                            "method": p.extraction_method,
                            "text": p.text,
                            "tables": p.tables,
                            "figure_refs": p.figure_refs,
                        }
                        for p in pages
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8")
            artifact_key = await self.file_service.save_processing_artifact(
                file_id=stored_file.id,
                subdir="extracted_text",
                filename="normalized.json",
                content=artifact_payload,
                content_type="application/json",
            )
            document.extracted_artifact_key = artifact_key

            # 5. Structure detection
            detected_sections = detect_document_structure(pages)
            section_rows: list[TeachingDocumentSection] = []
            for ds in detected_sections:
                sec_row = TeachingDocumentSection(
                    document_id=document.id,
                    title=ds.title,
                    level=ds.level,
                    section_type=ds.section_type,
                    start_page=ds.start_page,
                    end_page=ds.end_page,
                    uncertain=ds.uncertain,
                    order_idx=ds.order_idx,
                )
                self.session.add(sec_row)
                section_rows.append(sec_row)
            await self.session.flush()

            document.structure_json = {
                "chapters": [s.title for s in detected_sections if s.section_type == "chapter"],
                "sections_count": len(detected_sections),
                "has_uncertain_structure": any(s.uncertain for s in detected_sections),
            }

            # 6. Semantic/structural chunking
            chunk_payloads = chunk_document(pages, detected_sections)
            section_id_by_title = {row.title: row.id for row in section_rows}

            # 7. Embeddings via Mistral mistral-embed (1024-dim) if configured
            document.status = "embedding"
            await self.session.flush()

            embeddings: list[list[float] | None] = [None] * len(chunk_payloads)
            embed_model: str | None = None
            embed_warning: str | None = None

            if chunk_payloads:
                if self.registry.mistral.is_configured:
                    try:
                        emb_result = await self.embedding_service.embed_texts(
                            [c.content for c in chunk_payloads],
                            user_id=document.user_id,
                            task_type="document_embedding",
                        )
                        embeddings = list(emb_result.embeddings)
                        embed_model = emb_result.model
                    except (ProviderNotConfiguredError, UsageBudgetExceededError) as exc:
                        embed_warning = str(exc)
                else:
                    embed_warning = (
                        "Chunks extracted successfully, but MISTRAL_API_KEY is not configured "
                        "so 1024-dim vector embeddings were skipped."
                    )

            for cp, vec in zip(chunk_payloads, embeddings, strict=False):
                self.session.add(
                    TeachingDocumentChunk(
                        document_id=document.id,
                        user_id=document.user_id,
                        section_id=section_id_by_title.get(cp.section_title or ""),
                        page_number=cp.page_number,
                        chunk_index=cp.chunk_index,
                        content=cp.content,
                        content_hash=cp.content_hash,
                        token_count=cp.token_count,
                        metadata_json=cp.metadata,
                        embedding=vec,
                        embedding_model=embed_model,
                    )
                )

            document.status = "ready"
            document.error_message = embed_warning
            await self.file_service.repo.update_status(stored_file, processing_status="completed")
            await self.session.flush()

            # Clean temporary processing files for this file
            await self.file_service.cleanup_processing_temp(stored_file.id)

            await self.events.record(
                document.user_id,
                "document_processed",
                {
                    "document_id": str(document.id),
                    "page_count": len(pages),
                    "chunk_count": len(chunk_payloads),
                    "embedded": embed_model is not None,
                    "ocr_used": document.ocr_used,
                },
            )
            return document

        except Exception as exc:
            logger.error("document_processing_failed", document_id=str(document.id), error=str(exc))
            document.status = "failed"
            document.error_message = str(exc)
            await self.file_service.repo.update_status(stored_file, processing_status="failed")
            await self.session.flush()
            await self.events.record(
                document.user_id,
                "document_failed",
                {"document_id": str(document.id), "error": str(exc)[:300]},
            )
            return document

    async def _attempt_ocr(
        self,
        document: TeachingDocument,
        stored_file: StoredFile,
        raw_bytes: bytes,
        pages: list[ExtractedPage],
        scanned_page_count: int,
    ) -> tuple[bool, str | None]:
        """Invoke Mistral OCR 4.1 strictly when enabled, configured, and within budget."""
        mistral = self.registry.mistral
        if not mistral.ocr_enabled:
            return (
                False,
                "Scanned/image content detected. Mistral OCR 4.1 is disabled (MISTRAL_OCR_ENABLED=false).",
            )
        if not mistral.is_configured:
            return (
                False,
                "Scanned/image content detected. MISTRAL_API_KEY is not configured for OCR 4.1.",
            )

        try:
            await self.usage_tracker.check_budget(ocr_pages_requested=scanned_page_count)
        except UsageBudgetExceededError as exc:
            return False, str(exc)

        ocr_result = await mistral.ocr_document(raw_bytes, stored_file.mime_type)
        await self.usage_tracker.record(
            provider="mistral",
            model=ocr_result.model,
            task_type="document_ocr",
            usage=ocr_result.usage,
            user_id=document.user_id,
        )

        pages.clear()
        for op in ocr_result.pages:
            pages.append(
                ExtractedPage(
                    page_number=op.page_number,
                    text=op.markdown,
                    extraction_method=f"mistral:{ocr_result.model}",
                    tables=op.tables,
                    figure_refs=op.figure_refs,
                )
            )
        document.page_count = len(pages)
        document.ocr_used = True
        return True, None

    async def _persist_pages(self, document_id: UUID, pages: list[ExtractedPage], classification) -> None:
        needs_map = {r.page_number: r.needs_ocr for r in classification.page_results}
        for page in pages:
            self.session.add(
                TeachingDocumentPage(
                    document_id=document_id,
                    page_number=page.page_number,
                    extracted_text=page.text,
                    extraction_method=page.extraction_method,
                    needs_ocr=needs_map.get(page.page_number, False),
                    tables_json=page.tables,
                    figure_refs_json=page.figure_refs,
                )
            )
        await self.session.flush()
