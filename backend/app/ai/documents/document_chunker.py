"""Semantic & structural document chunker.

Design goals:
- Respect chapter/section/paragraph boundaries before splitting.
- Avoid breaking tables or mathematical equations unnecessarily.
- Preserve page numbers, section headings, and table/figure metadata.
- Deduplicate identical normalized chunks via SHA-256 content hashes.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from app.ai.documents.document_parser import ExtractedPage
from app.ai.documents.document_structure import DetectedSection
from app.core.config import settings

_PARAGRAPH_SPLIT_RE = re.compile(r"\n{2,}")


def estimate_tokens(text: str) -> int:
    """Fast deterministic token approximation (~4 chars/token for English/Hinglish)."""
    return max(1, (len(text) + 3) // 4)


def compute_chunk_hash(text: str) -> str:
    normalized = " ".join(text.lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _format_table_markdown(table: dict[str, Any]) -> str:
    rows = table.get("rows") or []
    if not rows:
        return ""
    lines = [" | ".join(str(c).strip() for c in row) for row in rows if row]
    return "\n".join(lines)


@dataclass
class ChunkPayload:
    chunk_index: int
    page_number: int
    content: str
    content_hash: str
    token_count: int
    section_title: str | None = None
    section_type: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _find_section_for_page(
    page_number: int, sections: list[DetectedSection]
) -> DetectedSection | None:
    best: DetectedSection | None = None
    for sec in sections:
        if sec.section_type not in {"chapter", "section", "topic", "subtopic"}:
            continue
        if sec.start_page <= page_number:
            best = sec
    return best


def chunk_document(
    pages: list[ExtractedPage],
    sections: list[DetectedSection],
    chunk_size_tokens: int | None = None,
    overlap_tokens: int | None = None,
) -> list[ChunkPayload]:
    """Create non-duplicate, boundary-aware chunks across extracted pages."""
    max_tokens = chunk_size_tokens or settings.RAG_CHUNK_SIZE_TOKENS
    overlap = overlap_tokens if overlap_tokens is not None else settings.RAG_CHUNK_OVERLAP_TOKENS

    chunks: list[ChunkPayload] = []
    seen_hashes: set[str] = set()
    chunk_idx = 0

    for page in pages:
        sec = _find_section_for_page(page.page_number, sections)
        sec_title = sec.title if sec else None
        sec_type = sec.section_type if sec else None

        units: list[str] = []
        raw_text = (page.text or "").strip()
        if raw_text:
            for para in _PARAGRAPH_SPLIT_RE.split(raw_text):
                p = para.strip()
                if p:
                    units.append(p)

        # Keep each table intact as its own structural unit
        for tbl in page.tables:
            rendered = _format_table_markdown(tbl)
            if rendered:
                units.append(f"[Table]\n{rendered}")

        if not units:
            continue

        buffer: list[str] = []
        buffer_tokens = 0

        def _flush(
            cur_page: ExtractedPage = page,
            cur_sec_title: str | None = sec_title,
            cur_sec_type: str | None = sec_type,
        ) -> None:
            nonlocal chunk_idx, buffer, buffer_tokens
            if not buffer:
                return
            content = "\n\n".join(buffer).strip()
            chash = compute_chunk_hash(content)
            if chash not in seen_hashes:
                seen_hashes.add(chash)
                chunks.append(
                    ChunkPayload(
                        chunk_index=chunk_idx,
                        page_number=cur_page.page_number,
                        content=content,
                        content_hash=chash,
                        token_count=estimate_tokens(content),
                        section_title=cur_sec_title,
                        section_type=cur_sec_type,
                        metadata={
                            "page_number": cur_page.page_number,
                            "section_title": cur_sec_title,
                            "section_type": cur_sec_type,
                            "figure_refs": list(cur_page.figure_refs),
                            "has_table": "[Table]" in content,
                        },
                    )
                )
                chunk_idx += 1

            # Carry trailing overlap paragraphs (by token budget) into next chunk
            if overlap > 0 and len(buffer) > 0:
                kept: list[str] = []
                kept_tokens = 0
                for item in reversed(buffer):
                    t = estimate_tokens(item)
                    if kept_tokens + t > overlap and kept:
                        break
                    kept.insert(0, item)
                    kept_tokens += t
                    if kept_tokens >= overlap:
                        break
                buffer = kept
                buffer_tokens = kept_tokens
            else:
                buffer = []
                buffer_tokens = 0

        for unit in units:
            u_tokens = estimate_tokens(unit)
            if buffer and buffer_tokens + u_tokens > max_tokens:
                _flush()
            # Avoid splitting math/table blocks unless vastly larger than max_tokens
            buffer.append(unit)
            buffer_tokens += u_tokens
            if buffer_tokens >= max_tokens:
                _flush()

        if buffer:
            content = "\n\n".join(buffer).strip()
            chash = compute_chunk_hash(content)
            if chash not in seen_hashes:
                seen_hashes.add(chash)
                chunks.append(
                    ChunkPayload(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        content=content,
                        content_hash=chash,
                        token_count=estimate_tokens(content),
                        section_title=sec_title,
                        section_type=sec_type,
                        metadata={
                            "page_number": page.page_number,
                            "section_title": sec_title,
                            "section_type": sec_type,
                            "figure_refs": list(page.figure_refs),
                            "has_table": "[Table]" in content,
                        },
                    )
                )
                chunk_idx += 1

    return chunks
