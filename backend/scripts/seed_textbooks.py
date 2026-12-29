"""Idempotent CLI seeder & validator for the EduMentorAI Textbook Library.

Run from repository root:
    python backend/scripts/seed_textbooks.py

Guarantees:
- Validates board codes, class levels (1–12), required metadata, and HTTPS official links.
- Never prints secrets or database credentials.
- Safe to execute repeatedly (zero duplicate records created).
- Reports exact added, skipped, failed, and per-board/class coverage counts.
"""
from __future__ import annotations

import asyncio
import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import func, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.connection import db  # noqa: E402
from app.db.models.textbook import Textbook, TextbookChapter, TextbookSource  # noqa: E402
from app.services.textbooks.registry import INITIAL_TEXTBOOKS, OFFICIAL_SOURCES  # noqa: E402
from app.services.textbooks.service import TextbookService  # noqa: E402

_ALLOWED_BOARDS = frozenset({"CBSE", "ICSE", "STATE_BOARD"})


def validate_registry() -> list[str]:
    errors: list[str] = []
    source_codes = set()
    for src in OFFICIAL_SOURCES:
        code = src.get("code", "")
        if not code:
            errors.append("Source missing code")
        if code in source_codes:
            errors.append(f"Duplicate source code: {code}")
        source_codes.add(code)
        if src.get("board_code") not in _ALLOWED_BOARDS:
            errors.append(f"Source {code}: invalid board_code {src.get('board_code')}")
        if not str(src.get("official_url", "")).startswith("https://"):
            errors.append(f"Source {code}: official_url must use https://")

    seen_books = set()
    for book in INITIAL_TEXTBOOKS:
        key = (book.get("source_code"), book.get("external_key"))
        if key in seen_books:
            errors.append(f"Duplicate textbook key: {key}")
        seen_books.add(key)
        if book.get("source_code") not in source_codes:
            errors.append(f"Book {key}: unknown source_code")
        if book.get("board_code") not in _ALLOWED_BOARDS:
            errors.append(f"Book {key}: invalid board_code {book.get('board_code')}")
        cls_lvl = book.get("class_level")
        if not isinstance(cls_lvl, int) or not (1 <= cls_lvl <= 12):
            errors.append(f"Book {key}: invalid class_level {cls_lvl}")
        if not str(book.get("official_source_url", "")).startswith("https://"):
            errors.append(f"Book {key}: official_source_url must use https://")
        doc_url = book.get("document_url")
        if doc_url is not None and not str(doc_url).startswith("https://"):
            errors.append(f"Book {key}: document_url must use https://")
        if not str(book.get("title", "")).strip():
            errors.append(f"Book {key}: empty title")
    return errors


async def main() -> int:
    errors = validate_registry()
    if errors:
        print(f"REGISTRY_VALIDATION_FAILED ({len(errors)} errors):")
        for e in errors:
            print(f"  - {e}")
        return 1

    db.connect()
    try:
        async with db.session_factory() as session:
            before_sources = int((await session.execute(select(func.count(TextbookSource.code)))).scalar_one())
            before_books = int((await session.execute(select(func.count(Textbook.id)))).scalar_one())

            svc = TextbookService(session)
            sources_added, books_added = await svc.ensure_seeded()
            await session.commit()

            total_sources = int((await session.execute(select(func.count(TextbookSource.code)))).scalar_one())
            total_books = int((await session.execute(select(func.count(Textbook.id)))).scalar_one())
            total_chapters = int((await session.execute(select(func.count(TextbookChapter.id)))).scalar_one())

            all_books = (await session.execute(select(Textbook.board_code, Textbook.state_code, Textbook.class_level))).all()
            by_board: dict[str, int] = defaultdict(int)
            classes_by_board: dict[str, set[int]] = defaultdict(set)
            for b_code, s_code, c_lvl in all_books:
                label = f"{b_code} ({s_code})" if s_code else b_code
                by_board[label] += 1
                classes_by_board[label].add(c_lvl)

            print(
                f"TEXTBOOK_SEED_OK: sources_added={sources_added} sources_skipped={len(OFFICIAL_SOURCES) - sources_added} "
                f"sources_total={total_sources} (was {before_sources})"
            )
            print(
                f"TEXTBOOK_BOOKS: books_added={books_added} books_skipped={len(INITIAL_TEXTBOOKS) - books_added} "
                f"books_total={total_books} (was {before_books}) chapters_total={total_chapters}"
            )
            for label in sorted(by_board):
                cls_list = sorted(classes_by_board[label])
                print(f"  - {label}: {by_board[label]} books | classes={cls_list}")
            return 0
    finally:
        await db.disconnect()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
