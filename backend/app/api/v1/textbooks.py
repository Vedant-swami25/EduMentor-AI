"""Textbook Library API routes (student discovery + restricted admin management)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.config import settings
from app.db.connection import get_db
from app.db.models.textbook import TextbookSource
from app.db.models.user import User
from app.schemas.textbook import (
    AdminCreateSourceRequest,
    AdminUpdateSourceRequest,
    AdminUpsertTextbookRequest,
    SyncResultResponse,
    TextbookChapterResponse,
    TextbookDetailResponse,
    TextbookListResponse,
    TextbookSourceResponse,
    TextbookSummaryResponse,
)
from app.services.textbooks.service import TextbookService

router = APIRouter(prefix="/textbooks", tags=["textbooks"])


def _require_admin(current_user: User = Depends(get_current_user)) -> User:
    allowlist = {
        email.strip().lower()
        for email in (settings.ADMIN_EMAILS or "").split(",")
        if email.strip()
    }
    if current_user.email.lower() not in allowlist:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access is required for textbook source management.",
        )
    return current_user


# ─── Public / Student Discovery Routes ───────────────────────────────

@router.get("/sources", response_model=list[TextbookSourceResponse])
async def list_sources(
    board: str | None = Query(default=None),
    state: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
) -> list[TextbookSourceResponse]:
    """List verified and extensible state-board textbook sources."""
    svc = TextbookService(session)
    sources = await svc.list_sources(board=board, state=state)
    return [TextbookSourceResponse.model_validate(s) for s in sources]


@router.get("", response_model=TextbookListResponse)
async def list_textbooks(
    board: str | None = Query(default=None),
    state: str | None = Query(default=None),
    class_level: int | None = Query(default=None, ge=1, le=12),
    subject: str | None = Query(default=None),
    medium: str | None = Query(default=None),
    syllabus_year: str | None = Query(default=None),
    access_type: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> TextbookListResponse:
    svc = TextbookService(session)
    items, total, mediums, years = await svc.list_textbooks(
        board=board,
        state=state,
        class_level=class_level,
        subject=subject,
        medium=medium,
        syllabus_year=syllabus_year,
        access_type=access_type,
        q=q,
        page=page,
        page_size=page_size,
    )
    return TextbookListResponse(
        items=[TextbookSummaryResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        available_mediums=mediums,
        available_years=years,
    )


@router.get("/{textbook_id}", response_model=TextbookDetailResponse)
async def get_textbook_detail(
    textbook_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> TextbookDetailResponse:
    svc = TextbookService(session)
    book = await svc.get_textbook(textbook_id)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Textbook not found.")
    chapters = await svc.get_chapters(book.id)
    summary = TextbookSummaryResponse.model_validate(book).model_dump()
    return TextbookDetailResponse(
        **summary,
        chapters=[TextbookChapterResponse.model_validate(c) for c in chapters],
    )


@router.get("/{textbook_id}/chapters", response_model=list[TextbookChapterResponse])
async def get_textbook_chapters(
    textbook_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> list[TextbookChapterResponse]:
    svc = TextbookService(session)
    book = await svc.get_textbook(textbook_id)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Textbook not found.")
    chapters = await svc.get_chapters(book.id)
    return [TextbookChapterResponse.model_validate(c) for c in chapters]


@router.get("/{textbook_id}/embed-check")
async def check_textbook_embed(
    textbook_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Indicate honestly whether authorized in-app embedding is permitted."""
    svc = TextbookService(session)
    book = await svc.get_textbook(textbook_id)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Textbook not found.")
    allowed = bool(
        book.embedding_allowed
        and book.access_type in {"authorized_pdf", "authorized_embedded_reader"}
        and book.document_url
    )
    return {
        "textbook_id": str(book.id),
        "embedding_allowed": allowed,
        "download_allowed": bool(book.download_allowed and book.redistribution_allowed),
        "access_type": book.access_type,
        "official_source_url": book.official_source_url,
        "reason": (
            "Authorized for in-app viewing."
            if allowed
            else "Source policy or framing headers prohibit embedding; open directly on the official portal."
        ),
    }


@router.get("/{textbook_id}/download")
async def download_textbook_guard(
    textbook_id: UUID,
    _current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Strictly enforce copyright rules — never proxy or redistribute restricted PDFs."""
    svc = TextbookService(session)
    book = await svc.get_textbook(textbook_id)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Textbook not found.")
    if not (book.download_allowed and book.redistribution_allowed):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Direct download/redistribution through EduMentorAI is not permitted for this textbook. "
                f"Please access it directly at the official source: {book.official_source_url}"
            ),
        )
    return {
        "textbook_id": str(book.id),
        "document_url": book.document_url,
        "official_source_url": book.official_source_url,
    }


# ─── Internal Admin Source Management (403 for students) ─────────────

@router.post(
    "/admin/sources",
    response_model=TextbookSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_source(
    payload: AdminCreateSourceRequest,
    _admin: User = Depends(_require_admin),
    session: AsyncSession = Depends(get_db),
) -> TextbookSourceResponse:
    existing = (
        await session.execute(select(TextbookSource).where(TextbookSource.code == payload.code))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"Source '{payload.code}' already exists."
        )
    src = TextbookSource(**payload.model_dump())
    session.add(src)
    await session.flush()
    await session.refresh(src)
    return TextbookSourceResponse.model_validate(src)


@router.patch("/admin/sources/{source_code}", response_model=TextbookSourceResponse)
async def admin_update_source(
    source_code: str,
    payload: AdminUpdateSourceRequest,
    _admin: User = Depends(_require_admin),
    session: AsyncSession = Depends(get_db),
) -> TextbookSourceResponse:
    src = (
        await session.execute(select(TextbookSource).where(TextbookSource.code == source_code))
    ).scalar_one_or_none()
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found.")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(src, k, v)
    await session.flush()
    await session.refresh(src)
    return TextbookSourceResponse.model_validate(src)


@router.post("/admin/sources/{source_code}/sync", response_model=SyncResultResponse)
async def admin_sync_source(
    source_code: str,
    _admin: User = Depends(_require_admin),
    session: AsyncSession = Depends(get_db),
) -> SyncResultResponse:
    svc = TextbookService(session)
    try:
        log = await svc.sync_source(source_code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return SyncResultResponse(
        source_code=log.source_code,
        status=log.status,
        items_checked=log.items_checked,
        items_added=log.items_added,
        items_updated=log.items_updated,
        items_marked_unavailable=log.items_marked_unavailable,
        error_message=log.error_message,
    )


@router.post("/admin/books", response_model=TextbookSummaryResponse)
async def admin_upsert_book(
    payload: AdminUpsertTextbookRequest,
    _admin: User = Depends(_require_admin),
    session: AsyncSession = Depends(get_db),
) -> TextbookSummaryResponse:
    svc = TextbookService(session)
    book = await svc.upsert_textbook(payload.model_dump())
    return TextbookSummaryResponse.model_validate(book)
