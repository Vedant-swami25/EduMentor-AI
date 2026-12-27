"""Sentence- and paragraph-aware narration segmentation (never cuts mid-sentence)."""
from __future__ import annotations

import re

from app.core.config import settings

# Matches sentence endings for English AND Hindi Devanagari danda (।)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।])\s+")


def split_narration_for_tts(
    text: str, max_chars: int | None = None
) -> list[str]:
    """Split long narration text into TTS-friendly chunks preserving sentence meaning."""
    limit = max_chars or settings.GEMINI_TTS_MAX_SEGMENT_CHARS
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= limit:
        return [cleaned]

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    chunks: list[str] = []
    current = ""

    def _push(piece: str) -> None:
        nonlocal current
        if not piece:
            return
        if not current:
            current = piece
        elif len(current) + 1 + len(piece) <= limit:
            current = f"{current} {piece}"
        else:
            chunks.append(current)
            current = piece

    for para in paragraphs:
        if len(para) <= limit:
            _push(para)
            continue

        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if s.strip()]
        for sentence in sentences:
            if len(sentence) <= limit:
                _push(sentence)
            else:
                # Last-resort clause split for runaway single sentences
                clauses = [c.strip() for c in re.split(r"(?<=[,;:])\s+", sentence) if c.strip()]
                for clause in clauses:
                    if len(clause) <= limit:
                        _push(clause)
                    else:
                        for start in range(0, len(clause), limit):
                            _push(clause[start : start + limit].strip())

    if current:
        chunks.append(current)
    return chunks
