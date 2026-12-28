"""Document processing pipeline using existing StorageService (D:\\EduMentorAI) and honest OCR."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.documents.document_chunker import chunk_document
from app.ai.documents.document_classifier import DocumentClassifier
from app.ai.documents.document_parser import (
    ExtractedPage,
    is_garbled_font_text,
    parse_document_locally,
)
from app.ai.documents.document_structure import (
    detect_document_structure,
    summarize_structure,
)
from app.ai.documents.local_ocr import (
    is_local_ocr_available,
    ocr_image_bytes,
    render_pdf_page_to_png,
)
from app.ai.documents.local_ocr import (
    is_local_ocr_available,
    ocr_image_bytes,
    render_pdf_page_to_png,
)
from app.core.config import settings
from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.providers.base_provider import (
    ProviderError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    UsageBudgetExceededError,
)
from app.ai.rag.embedding_service import EmbeddingService
from app.core.config import settings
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
    2. Local text/table extraction FIRST (PDF, DOCX, PPTX, TXT).
    3. Scanned-page classification -> stop honestly at ``ocr_required`` when no OCR
       engine is configured (Jina Embeddings/Reranker do not provide OCR).
    4. Normalize & save extracted text artifact to ``D:\\EduMentorAI\\processing\\extracted_text``.
    5. Structure detection (chapters, sections, topics, definitions, examples, formulas).
    6. Semantic/structural chunking + deduplication + 1024-dim ``jina-embeddings-v5-text-small`` vectors.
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
            jina=self.registry.jina, usage_tracker=self.usage_tracker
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

            # Flag PDFs whose embedded fonts lack ToUnicode mappings (garbled dingbats/CID glyphs)
            garbled_pages = [
                p.page_number
                for p in pages
                if p.extraction_method == "pymupdf" and is_garbled_font_text(p.text)
            ]
            if garbled_pages and len(garbled_pages) >= max(1, len(pages) // 2):
                document.ocr_required = True
                ocr_ok, ocr_note = await self._attempt_ocr(
                    document, stored_file, raw_bytes, pages, garbled_pages
                )
                if not ocr_ok:
                    note = (
                        "This PDF uses non-standard embedded font encoding so its text could not "
                        "be read accurately without OCR. "
                        + (ocr_note or "Please upload a text-selectable PDF or DOCX copy.")
                    )
                    document.status = "ocr_required"
                    document.error_message = note
                    await self.file_service.repo.update_status(
                        stored_file, processing_status="ocr_required"
                    )
                    await self.session.flush()
                    await self.events.record(
                        document.user_id,
                        "document_ocr_required",
                        {"document_id": str(document.id), "reason": "garbled_font_encoding"},
                    )
                    return document

            # 3. Classify scanned vs text pages
            classification = self.classifier.classify(pages)
            document.ocr_required = classification.ocr_required

            if classification.ocr_required:
                ocr_ok, ocr_note = await self._attempt_ocr(
                    document,
                    stored_file,
                    raw_bytes,
                    pages,
                    classification.pages_needing_ocr,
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
                            "ocr_confidence": p.ocr_confidence,
                            "ocr_warnings": p.ocr_warnings,
                            "visual_note": p.visual_note,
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

            struct_summary = summarize_structure(detected_sections, pages)
            ocr_confs = [p.ocr_confidence for p in pages if p.ocr_confidence is not None]
            ocr_warns = [w for p in pages for w in p.ocr_warnings]
            visual_notes = [p.visual_note for p in pages if p.visual_note]
            if document.ocr_used or ocr_confs:
                struct_summary["ocr_used"] = document.ocr_used
                struct_summary["ocr_mean_confidence"] = (
                    round(sum(ocr_confs) / len(ocr_confs), 1) if ocr_confs else None
                )
                struct_summary["ocr_pages_count"] = len(ocr_confs)
                struct_summary["ocr_warnings"] = list(dict.fromkeys(ocr_warns))[:10]
            if visual_notes:
                struct_summary["visual_note"] = visual_notes[0]
            document.structure_json = struct_summary

            # 6. Semantic/structural chunking
            chunk_payloads = chunk_document(pages, detected_sections)
            section_id_by_title = {row.title: row.id for row in section_rows}

            # 7. Embeddings via Jina jina-embeddings-v5-text-small (1024-dim) if configured
            document.status = "embedding"
            await self.session.flush()

            embeddings: list[list[float] | None] = [None] * len(chunk_payloads)
            embed_model: str | None = None
            embed_warning: str | None = None

            if chunk_payloads:
                if self.registry.jina.is_configured:
                    try:
                        emb_result = await self.embedding_service.embed_texts(
                            [c.content for c in chunk_payloads],
                            user_id=document.user_id,
                            task_type="document_embedding",
                            jina_task="retrieval.passage",
                        )
                        embeddings = list(emb_result.embeddings)
                        embed_model = emb_result.model
                    except (
                        ProviderNotConfiguredError,
                        UsageBudgetExceededError,
                        ProviderRateLimitError,
                        ProviderTimeoutError,
                        ProviderError,
                    ) as exc:
                        # Preserve extracted pages/sections/chunks even if embedding fails
                        error_category = (
                            "embedding_rate_limited"
                            if isinstance(exc, ProviderRateLimitError)
                            else "embedding_timeout"
                            if isinstance(exc, ProviderTimeoutError)
                            else "embedding_budget_exceeded"
                            if isinstance(exc, UsageBudgetExceededError)
                            else "embedding_unavailable"
                        )
                        logger.warning(
                            "document_embedding_skipped",
                            document_id=str(document.id),
                            provider="jina",
                            error_category=error_category,
                            status_code=getattr(exc, "status_code", None),
                            internal_detail=getattr(exc, "internal_detail", None),
                        )
                        embed_warning = (
                            "Document text was extracted, but indexing is temporarily rate-limited. "
                            "You can retry indexing later."
                            if isinstance(exc, ProviderRateLimitError)
                            else "Document text was extracted, but indexing could not finish right now. "
                            "Please retry later."
                        )
                else:
                    embed_warning = (
                        "Chunks extracted successfully, but JINA_API_KEY is not configured "
                        "so 1024-dim vector embeddings were skipped."
                    )
            else:
                embed_warning = "No extractable text was found in this document."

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
            quality_note: str | None = None
            if document.ocr_used:
                ocr_confs_final = [p.ocr_confidence for p in pages if p.ocr_confidence is not None]
                if ocr_confs_final and (sum(ocr_confs_final) / len(ocr_confs_final)) < settings.OCR_MIN_CONFIDENCE:
                    quality_note = (
                        f"Text was extracted with low scan quality "
                        f"({round(sum(ocr_confs_final) / len(ocr_confs_final), 1)}% confidence). "
                        "Consider uploading a clearer photo for best lesson accuracy."
                    )
                elif any(p.visual_note for p in pages):
                    quality_note = (
                        "Text extracted locally. Diagrams and charts are preserved as images "
                        "but are not yet visually interpreted."
                    )
            combined_warnings = [w for w in (embed_warning, quality_note) if w]
            document.error_message = " ".join(combined_warnings) if combined_warnings else None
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
            logger.error(
                "document_processing_failed",
                document_id=str(document.id),
                error_category=type(exc).__name__,
                error=str(exc)[:500],
            )
            # If the DB transaction was invalidated (e.g., encoding/constraint error),
            # roll back cleanly before recording the failed status safely.
            try:
                document.status = "failed"
                document.error_message = (
                    "This document could not be processed due to an unreadable file or encoding issue. "
                    "Please try a standard PDF, DOCX, PPTX, or TXT file."
                )
                await self.file_service.repo.update_status(stored_file, processing_status="failed")
                await self.session.flush()
                await self.events.record(
                    document.user_id,
                    "document_failed",
                    {"document_id": str(document.id), "error_type": type(exc).__name__},
                )
            except Exception:
                await self.session.rollback()
                raise
            return document

    async def _attempt_ocr(
        self,
        document: TeachingDocument,
        stored_file: StoredFile,
        raw_bytes: bytes,
        pages: list[ExtractedPage],
        page_numbers: list[int],
    ) -> tuple[bool, str | None]:
        """Run local-first OCR (PyMuPDF + OpenCV + Tesseract) ONLY on scanned/image pages.

        Never calls paid APIs, external SaaS, NVIDIA, or Gemini.
        """
        if not is_local_ocr_available():
            return (
                False,
                "Scanned/image content detected. No OCR service is currently enabled. "
                "Please upload a text-selectable PDF, DOCX, PPTX, or TXT file.",
            )

        if len(page_numbers) > settings.OCR_MAX_PAGES:
            return (
                False,
                f"This document has {len(page_numbers)} scanned pages, exceeding the "
                f"local OCR limit ({settings.OCR_MAX_PAGES} pages per document). "
                "Please split it into smaller PDFs and upload separately.",
            )

        is_image = (stored_file.mime_type or "").startswith("image/")
        pages_by_num = {p.page_number: p for p in pages}
        extracted_any = False
        warnings: list[str] = []

        for pnum in page_numbers:
            target_page = pages_by_num.get(pnum)
            if target_page is None:
                continue
            try:
                img_bytes = raw_bytes if is_image else render_pdf_page_to_png(raw_bytes, pnum)
                ocr_out = ocr_image_bytes(img_bytes)
            except ValueError as exc:
                warnings.append(f"Page {pnum}: {exc}")
                continue
            except Exception as exc:
                logger.warning(
                    "local_ocr_page_error",
                    document_id=str(document.id),
                    page_number=pnum,
                    error=type(exc).__name__,
                )
                warnings.append(f"Page {pnum}: OCR processing error ({type(exc).__name__}).")
                continue

            target_page.ocr_confidence = ocr_out.confidence
            target_page.ocr_warnings = list(ocr_out.warnings)
            if ocr_out.text.strip():
                target_page.text = ocr_out.text.strip()
                target_page.extraction_method = f"tesseract:{ocr_out.languages_used}"
                extracted_any = True
            else:
                warnings.extend(f"Page {pnum}: {w}" for w in ocr_out.warnings)

        if not extracted_any:
            reason = (
                warnings[0]
                if warnings
                else "No readable text could be extracted from this scanned document or image."
            )
            return False, reason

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
