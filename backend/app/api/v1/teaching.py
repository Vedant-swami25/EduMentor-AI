"""Phase 2 authenticated Teaching Room API routes."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.documents.document_service import DocumentService
from app.ai.orchestrator.orchestrator import EduMentorOrchestrator
from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.orchestrator.usage_tracker import UsageTracker
from app.api.v1.deps import get_current_user
from app.core.config import settings
from app.core.logging import get_logger
from app.db.connection import get_db
from app.db.models.teaching import LessonMessage, TeachingDocument, TeachingLesson
from app.db.models.user import User
from app.db.repositories.learning_events import LearningEventRepository
from app.schemas.teaching import (
    AskQuestionRequest,
    GenerateLessonRequest,
    LessonMessageRequest,
    LessonMessageResponse,
    OrchestratorAPIResponse,
    TeachingDocumentListResponse,
    TeachingDocumentResponse,
    TeachingDocumentSectionResponse,
    TeachingLessonDetail,
    TeachingLessonSummary,
)
from app.services.storage.file_service import FileValidationError

router = APIRouter(prefix="/teaching", tags=["teaching"])
logger = get_logger("teaching_api")


def _doc_response(
    doc: TeachingDocument,
    chunk_count: int = 0,
    embedded_count: int = 0,
    is_duplicate: bool = False,
) -> TeachingDocumentResponse:
    return TeachingDocumentResponse(
        id=doc.id,
        user_id=doc.user_id,
        stored_file_id=doc.stored_file_id,
        title=doc.title,
        mime_type=doc.mime_type,
        page_count=doc.page_count,
        status=doc.status,
        ocr_required=doc.ocr_required,
        ocr_used=doc.ocr_used,
        error_message=doc.error_message,
        structure_json=doc.structure_json or {},
        chunk_count=chunk_count,
        embedded_chunk_count=embedded_count,
        is_duplicate=is_duplicate,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


# ─── Documents ────────────────────────────────────────

@router.post(
    "/documents",
    response_model=TeachingDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_teaching_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Query(default=None, max_length=300),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TeachingDocumentResponse:
    """Upload a study document to D:\\EduMentorAI and run the honest processing pipeline."""
    correlation_id = getattr(request.state, "correlation_id", None)
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    try:
        content = await file.read(max_bytes + 1)
    except Exception as exc:
        logger.warning(
            "document_upload_read_failed",
            correlation_id=correlation_id,
            error_category="upload_read_failed",
            error=type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not read the uploaded file. Please try again.",
        ) from exc

    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size ({settings.MAX_UPLOAD_SIZE_MB} MB).",
        )

    service = DocumentService(session)
    try:
        doc, _stored, is_dup = await service.upload_and_process(
            user_id=current_user.id,
            filename=file.filename or "document",
            content_type=file.content_type,
            content=content,
            title=title,
            auto_process=True,
        )
    except FileValidationError as exc:
        logger.info(
            "document_upload_rejected",
            correlation_id=correlation_id,
            error_category="file_validation_failed",
            content_type=(file.content_type or "unknown"),
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except OSError as exc:
        logger.error(
            "document_upload_storage_unavailable",
            correlation_id=correlation_id,
            error_category="storage_unavailable",
            error=type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="File storage is temporarily unavailable. Please try again later.",
        ) from exc

    total_chunks, embedded_chunks = await service.get_chunk_count(doc.id)
    return _doc_response(doc, total_chunks, embedded_chunks, is_duplicate=is_dup)


@router.get("/documents", response_model=TeachingDocumentListResponse)
async def list_teaching_documents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TeachingDocumentListResponse:
    service = DocumentService(session)
    docs, total = await service.list_documents(current_user.id, page=page, page_size=page_size)
    items: list[TeachingDocumentResponse] = []
    for doc in docs:
        c_total, c_emb = await service.get_chunk_count(doc.id)
        items.append(_doc_response(doc, c_total, c_emb))
    return TeachingDocumentListResponse(
        documents=items, total=total, page=page, page_size=page_size
    )


@router.get("/documents/{document_id}", response_model=TeachingDocumentResponse)
async def get_teaching_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TeachingDocumentResponse:
    service = DocumentService(session)
    doc = await service.get_document(current_user.id, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    c_total, c_emb = await service.get_chunk_count(doc.id)
    return _doc_response(doc, c_total, c_emb)


@router.get(
    "/documents/{document_id}/structure",
    response_model=list[TeachingDocumentSectionResponse],
)
async def get_document_structure(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[TeachingDocumentSectionResponse]:
    service = DocumentService(session)
    doc = await service.get_document(current_user.id, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    sections = await service.get_sections(current_user.id, document_id)
    return [TeachingDocumentSectionResponse.model_validate(s) for s in sections]


@router.post("/documents/{document_id}/retry", response_model=TeachingDocumentResponse)
async def retry_document_processing(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TeachingDocumentResponse:
    service = DocumentService(session)
    doc = await service.retry_processing(current_user.id, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    c_total, c_emb = await service.get_chunk_count(doc.id)
    return _doc_response(doc, c_total, c_emb)


@router.delete("/documents/{document_id}")
async def delete_teaching_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    service = DocumentService(session)
    removed = await service.delete_document(current_user.id, document_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return {"success": True, "document_id": str(document_id)}


@router.get("/processing/{document_id}")
async def get_processing_status(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    service = DocumentService(session)
    doc = await service.get_document(current_user.id, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    c_total, c_emb = await service.get_chunk_count(doc.id)
    return {
        "document_id": str(doc.id),
        "status": doc.status,
        "page_count": doc.page_count,
        "ocr_required": doc.ocr_required,
        "ocr_used": doc.ocr_used,
        "chunk_count": c_total,
        "embedded_chunk_count": c_emb,
        "error_message": doc.error_message,
        "updated_at": doc.updated_at.isoformat(),
    }


# ─── Lessons & Topics ─────────────────────────────────

@router.post("/topics/lesson", response_model=OrchestratorAPIResponse)
@router.post("/lessons", response_model=OrchestratorAPIResponse)
async def generate_lesson(
    request: Request,
    payload: GenerateLessonRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrchestratorAPIResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    orchestrator = EduMentorOrchestrator(session, correlation_id=correlation_id)
    result = await orchestrator.generate_lesson(
        user_id=current_user.id,
        topic=payload.topic.strip(),
        mode=payload.mode,
        language=payload.language,
        document_id=payload.document_id,
        answer_source=payload.answer_source,
        exam_details=payload.exam_details,
    )
    return OrchestratorAPIResponse(
        success=result.success,
        data=result.data,
        providers_used=result.providers_used,
        grounded=result.grounded,
        error=result.error,
        error_code=result.error_code,
    )


@router.get("/lessons", response_model=list[TeachingLessonSummary])
async def list_lessons(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[TeachingLessonSummary]:
    result = await session.execute(
        select(TeachingLesson)
        .where(TeachingLesson.user_id == current_user.id)
        .order_by(TeachingLesson.created_at.desc())
        .limit(limit)
    )
    return [TeachingLessonSummary.model_validate(row) for row in result.scalars().all()]


@router.get("/lessons/{lesson_id}", response_model=TeachingLessonDetail)
async def get_lesson_detail(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> TeachingLessonDetail:
    result = await session.execute(
        select(TeachingLesson).where(
            TeachingLesson.id == lesson_id,
            TeachingLesson.user_id == current_user.id,
        )
    )
    lesson = result.scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    return TeachingLessonDetail.model_validate(lesson)


@router.post("/lessons/{lesson_id}/complete")
async def mark_lesson_completed(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    result = await session.execute(
        select(TeachingLesson).where(
            TeachingLesson.id == lesson_id,
            TeachingLesson.user_id == current_user.id,
        )
    )
    lesson = result.scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    lesson.completed = True
    await session.flush()
    await LearningEventRepository(session).record(
        current_user.id,
        "lesson_completed",
        {"lesson_id": str(lesson.id), "topic": lesson.topic},
    )
    return {"success": True, "lesson_id": str(lesson.id), "completed": True}


@router.get("/lessons/{lesson_id}/messages", response_model=list[LessonMessageResponse])
async def list_lesson_messages(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[LessonMessageResponse]:
    """Load persistent follow-up conversation history for a student's own lesson."""
    lesson = (
        await session.execute(
            select(TeachingLesson).where(
                TeachingLesson.id == lesson_id,
                TeachingLesson.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    rows = (
        await session.execute(
            select(LessonMessage)
            .where(LessonMessage.lesson_id == lesson.id, LessonMessage.user_id == current_user.id)
            .order_by(LessonMessage.created_at)
        )
    ).scalars().all()
    return [LessonMessageResponse.model_validate(r) for r in rows]


@router.post("/lessons/{lesson_id}/messages", response_model=OrchestratorAPIResponse)
async def send_lesson_message(
    request: Request,
    lesson_id: UUID,
    payload: LessonMessageRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrchestratorAPIResponse:
    """Send a follow-up question/doubt/example/summary request inside an active lesson."""
    correlation_id = getattr(request.state, "correlation_id", None)
    orchestrator = EduMentorOrchestrator(session, correlation_id=correlation_id)
    result = await orchestrator.reply_to_lesson(
        user_id=current_user.id,
        lesson_id=lesson_id,
        message=payload.message.strip(),
        answer_source=payload.answer_source,
        language=payload.language,
    )
    if result.error_code == "LESSON_NOT_FOUND":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    return OrchestratorAPIResponse(
        success=result.success,
        data=result.data,
        providers_used=result.providers_used,
        grounded=result.grounded,
        error=result.error,
        error_code=result.error_code,
    )


# ─── Questions (RAG / General / Hybrid) ───────────────

@router.post("/questions", response_model=OrchestratorAPIResponse)
async def ask_question(
    request: Request,
    payload: AskQuestionRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrchestratorAPIResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    orchestrator = EduMentorOrchestrator(session, correlation_id=correlation_id)
    result = await orchestrator.answer_question(
        user_id=current_user.id,
        question=payload.question.strip(),
        answer_source=payload.answer_source,
        document_ids=payload.document_ids or None,
        language=payload.language,
    )
    return OrchestratorAPIResponse(
        success=result.success,
        data=result.data,
        providers_used=result.providers_used,
        grounded=result.grounded,
        error=result.error,
        error_code=result.error_code,
    )


# ─── Provider Status & Usage Summary ──────────────────

@router.get("/providers/status")
async def get_providers_status(
    _current_user: User = Depends(get_current_user),
) -> dict:
    registry = ProviderRegistry()
    return {
        "primary_brain": settings.NVIDIA_MODEL,
        "providers": registry.get_all_statuses(),
    }


@router.get("/library")
async def list_unified_learning_library(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Unified chronological student library containing uploaded documents,
    AI-generated notes/lessons, and generated video lessons (zero duplicates).
    """
    from app.db.models.media import VideoAsset

    uid = current_user.id
    docs = (
        await session.execute(
            select(TeachingDocument)
            .where(TeachingDocument.user_id == uid)
            .order_by(TeachingDocument.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    lessons = (
        await session.execute(
            select(TeachingLesson)
            .where(TeachingLesson.user_id == uid)
            .order_by(TeachingLesson.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    videos = (
        await session.execute(
            select(VideoAsset)
            .where(VideoAsset.user_id == uid)
            .order_by(VideoAsset.created_at.desc())
            .limit(100)
        )
    ).scalars().all()

    lesson_title_map = {
        les.id: str((les.lesson_json or {}).get("lesson_title") or les.topic)
        for les in lessons
    }
    items: list[dict] = []
    for d in docs:
        items.append(
            {
                "id": f"doc:{d.id}",
                "entity_id": str(d.id),
                "origin": "uploaded",
                "content_type": "uploaded_document",
                "title": d.title,
                "subtitle": d.mime_type,
                "status": d.status,
                "open_href": f"/teaching-room?doc={d.id}",
                "download_path": None,
                "created_at": d.created_at.isoformat(),
            }
        )
    notes_topics = {
        (les.topic or "").strip().lower()
        for les in lessons
        if les.providers_used_json != ["auto_video"]
        and not (les.lesson_json or {}).get("_video_pending")
    }
    for les in lessons:
        lj = les.lesson_json or {}
        if lj.get("_video_pending"):
            continue
        if (
            les.providers_used_json == ["auto_video"]
            and (les.topic or "").strip().lower() in notes_topics
        ):
            continue
        title = lesson_title_map[les.id]
        items.append(
            {
                "id": f"lesson:{les.id}",
                "entity_id": str(les.id),
                "origin": "generated",
                "content_type": "notes",
                "title": title,
                "subtitle": f"{les.topic} · {les.language.upper()}",
                "status": "completed" if les.completed else "ready",
                "open_href": f"/teaching-room?topic={les.topic}",
                "download_path": None,
                "created_at": les.created_at.isoformat(),
            }
        )
    for v in videos:
        title = lesson_title_map.get(v.lesson_id, "Video Lesson")
        suffix = f" (Part {v.part_number}/{v.total_parts})" if v.total_parts > 1 else ""
        items.append(
            {
                "id": f"video:{v.id}",
                "entity_id": str(v.id),
                "origin": "generated",
                "content_type": "video",
                "title": f"{title}{suffix}",
                "subtitle": f"{round(v.duration_sec or 0)}s · {v.language.upper()}",
                "status": v.status,
                "open_href": "/teaching-room",
                "download_path": f"/api/v1/teaching/media/video/{v.id}",
                "created_at": v.created_at.isoformat(),
            }
        )

    items.sort(key=lambda x: x["created_at"], reverse=True)
    return {"items": items, "total": len(items)}


@router.get("/usage/summary")
async def get_usage_summary(
    _current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await UsageTracker(session).get_daily_totals()
