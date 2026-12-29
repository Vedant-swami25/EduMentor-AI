"""Textbook Library service: idempotent seeding, filtering, copyright enforcement & sync."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import UUID

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.textbook import (
    Textbook,
    TextbookChapter,
    TextbookSource,
    TextbookSyncLog,
)
from app.services.textbooks.registry import INITIAL_TEXTBOOKS, OFFICIAL_SOURCES

logger = get_logger("textbook_service")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TextbookService:
    """Centralized, copyright-safe textbook catalogue service."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def ensure_seeded(self) -> tuple[int, int]:
        """Idempotently seed official sources and verified textbook metadata.

        Never overwrites admin-modified permissions or deletes existing records.
        """
        existing_sources = {
            row.code: row
            for row in (await self.session.execute(select(TextbookSource))).scalars().all()
        }
        sources_added = 0
        for src in OFFICIAL_SOURCES:
            if src["code"] not in existing_sources:
                row = TextbookSource(**src)
                self.session.add(row)
                existing_sources[src["code"]] = row
                sources_added += 1
        if sources_added:
            await self.session.flush()

        existing_books = {
            (row.source_code, row.external_key): row
            for row in (await self.session.execute(select(Textbook))).scalars().all()
        }
        books_added = 0
        now = utcnow()
        books_with_chapters: list[tuple[Textbook, list[dict]]] = []
        for item in INITIAL_TEXTBOOKS:
            key = (item["source_code"], item["external_key"])
            if key in existing_books:
                continue
            chapters = item.get("chapters") or []
            payload = {k: v for k, v in item.items() if k != "chapters"}
            book = Textbook(**payload, metadata_verified_at=now, last_checked_at=now)
            self.session.add(book)
            if chapters:
                books_with_chapters.append((book, chapters))
            existing_books[key] = book
            books_added += 1

        if books_added:
            await self.session.flush()
            for book, chapters in books_with_chapters:
                for ch in chapters:
                    self.session.add(
                        TextbookChapter(
                            textbook_id=book.id,
                            chapter_number=ch["chapter_number"],
                            title=ch["title"],
                            description=ch.get("description"),
                            topics_json=list(ch.get("topics") or []),
                            official_chapter_url=ch.get("official_chapter_url"),
                            start_page=ch.get("start_page"),
                            is_sample=bool(ch.get("is_sample", False)),
                        )
                    )
            if books_with_chapters:
                await self.session.flush()
        return sources_added, books_added

    async def list_sources(
        self,
        board: str | None = None,
        state: str | None = None,
        include_inactive: bool = False,
    ) -> list[TextbookSource]:
        await self.ensure_seeded()
        stmt = select(TextbookSource)
        if not include_inactive:
            stmt = stmt.where(TextbookSource.is_active.is_(True))
        if board:
            stmt = stmt.where(TextbookSource.board_code == board.upper())
        if state:
            stmt = stmt.where(TextbookSource.state_code == state.upper())
        stmt = stmt.order_by(
            TextbookSource.integration_status.desc(),
            TextbookSource.board_code,
            TextbookSource.name,
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_textbooks(
        self,
        board: str | None = None,
        state: str | None = None,
        class_level: int | None = None,
        subject: str | None = None,
        medium: str | None = None,
        syllabus_year: str | None = None,
        access_type: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 24,
    ) -> tuple[list[Textbook], int, list[str], list[str]]:
        await self.ensure_seeded()
        filters = []
        if board:
            filters.append(Textbook.board_code == board.upper())
        if state:
            filters.append(Textbook.state_code == state.upper())
        if class_level is not None:
            filters.append(Textbook.class_level == class_level)
        if subject:
            s_low = f"%{subject.strip().lower()}%"
            filters.append(func.lower(Textbook.subject_name).like(s_low))
        if medium:
            filters.append(func.lower(Textbook.medium) == medium.strip().lower())
        if syllabus_year:
            filters.append(Textbook.syllabus_year == syllabus_year.strip())
        if access_type:
            filters.append(Textbook.access_type == access_type.strip())
        if q and q.strip():
            term = f"%{q.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(Textbook.title).like(term),
                    func.lower(Textbook.subject_name).like(term),
                    func.lower(Textbook.source_name).like(term),
                    func.lower(func.coalesce(Textbook.publisher, "")).like(term),
                )
            )

        count_stmt = select(func.count(Textbook.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = select(Textbook)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(Textbook.board_code, Textbook.class_level, Textbook.subject_name, Textbook.title)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        items = list((await self.session.execute(stmt)).scalars().all())

        mediums_res = (
            await self.session.execute(
                select(Textbook.medium).distinct().order_by(Textbook.medium)
            )
        ).scalars().all()
        years_res = (
            await self.session.execute(
                select(Textbook.syllabus_year)
                .where(Textbook.syllabus_year.is_not(None))
                .distinct()
                .order_by(Textbook.syllabus_year.desc())
            )
        ).scalars().all()
        return items, total, list(mediums_res), list(years_res)

    async def get_textbook(self, textbook_id: UUID) -> Textbook | None:
        await self.ensure_seeded()
        res = await self.session.execute(select(Textbook).where(Textbook.id == textbook_id))
        return res.scalar_one_or_none()

    async def get_chapters(self, textbook_id: UUID) -> list[TextbookChapter]:
        res = await self.session.execute(
            select(TextbookChapter)
            .where(TextbookChapter.textbook_id == textbook_id)
            .order_by(TextbookChapter.chapter_number)
        )
        return list(res.scalars().all())

    async def upsert_textbook(self, data: dict) -> Textbook:
        """Idempotently create/update a textbook keyed by (source_code, external_key)."""
        res = await self.session.execute(
            select(Textbook).where(
                Textbook.source_code == data["source_code"],
                Textbook.external_key == data["external_key"],
            )
        )
        existing = res.scalar_one_or_none()
        now = utcnow()
        if existing is not None:
            for field, value in data.items():
                setattr(existing, field, value)
            existing.last_checked_at = now
            existing.metadata_verified_at = now
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        book = Textbook(**data, metadata_verified_at=now, last_checked_at=now)
        self.session.add(book)
        await self.session.flush()
        await self.session.refresh(book)
        return book

    async def sync_source(self, source_code: str) -> TextbookSyncLog:
        """Perform a controlled, rate-limited availability check for a permitted source.

        Never downloads copyrighted PDFs, never bypasses 403/login/CAPTCHA, and
        never silently deletes existing textbook records.
        """
        await self.ensure_seeded()
        src = (
            await self.session.execute(
                select(TextbookSource).where(TextbookSource.code == source_code)
            )
        ).scalar_one_or_none()
        if src is None:
            raise ValueError(f"Unknown textbook source: {source_code}")

        log = TextbookSyncLog(source_code=source_code, status="partial", started_at=utcnow())
        self.session.add(log)
        await self.session.flush()

        if not src.automated_sync_allowed:
            log.status = "skipped_policy"
            log.error_message = (
                "Automated synchronization is disabled by source copyright/robots policy."
            )
            log.completed_at = utcnow()
            src.last_sync_status = "skipped_policy"
            src.last_sync_error = log.error_message
            await self.session.flush()
            return log

        books = list(
            (
                await self.session.execute(
                    select(Textbook).where(Textbook.source_code == source_code)
                )
            ).scalars().all()
        )
        checked = 0
        updated = 0
        unavailable = 0
        seen_urls: dict[str, str] = {}
        last_err: str | None = None

        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            for book in books:
                url = book.document_url or book.official_source_url
                if url not in seen_urls:
                    try:
                        res = await client.head(url)
                        seen_urls[url] = "link_verified" if res.status_code < 400 else "unavailable"
                        if res.status_code >= 400:
                            last_err = f"HTTP {res.status_code} at {url}"
                    except Exception as exc:
                        seen_urls[url] = "unavailable"
                        last_err = f"{type(exc).__name__} at {url}"
                    await asyncio.sleep(0.25)  # Gentle rate limiting

                checked += 1
                new_status = seen_urls[url]
                if book.availability_status != new_status:
                    book.availability_status = new_status
                    updated += 1
                    if new_status == "unavailable":
                        unavailable += 1
                book.last_checked_at = utcnow()

        now = utcnow()
        log.items_checked = checked
        log.items_updated = updated
        log.items_marked_unavailable = unavailable
        log.error_message = last_err
        log.status = "success" if last_err is None else "partial"
        log.completed_at = now
        src.last_synced_at = now
        src.last_sync_status = log.status
        src.last_sync_error = last_err
        await self.session.flush()
        logger.info(
            "textbook_source_synced",
            source_code=source_code,
            status=log.status,
            checked=checked,
            unavailable=unavailable,
        )
        return log
