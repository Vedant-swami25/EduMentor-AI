"""Structural heading/chapter/topic/definition/formula/exercise detector.

Never invents missing content; marks heuristic detections with ``uncertain=True``
when formatting confidence is low.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.documents.document_parser import ExtractedPage

_CHAPTER_RE = re.compile(r"^(?:chapter|unit|module)\s+(\d+|[ivxlcdm]+)[:.\-\s]*(.+)?$", re.IGNORECASE)
_MD_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")
_NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+){0,2})\s+([A-Z][^\n]{2,90})$")
_DEF_RE = re.compile(r"^(?:definition|note|important)\s*[:\-]\s*(.+)$", re.IGNORECASE)
_EXAMPLE_RE = re.compile(r"^(?:example|worked example|illustration)\s*(\d*)[:.\-\s]*(.*)$", re.IGNORECASE)
_EXERCISE_RE = re.compile(r"^(?:exercise|exercises|practice questions?|questions?)\s*[:.\-\d]*", re.IGNORECASE)
_FORMULA_RE = re.compile(r"[=≈±×÷∑∫√]|(?:\^2|\^3)")


@dataclass
class DetectedSection:
    title: str
    level: int
    section_type: str  # chapter | section | topic | subtopic | definition | example | formula | exercise
    start_page: int
    end_page: int | None = None
    uncertain: bool = False
    order_idx: int = 0


def detect_document_structure(pages: list[ExtractedPage]) -> list[DetectedSection]:
    """Extract structural landmarks across normalized pages."""
    sections: list[DetectedSection] = []
    seen_titles: set[tuple[str, int]] = set()
    order = 0

    for page in pages:
        for raw_line in (page.text or "").splitlines():
            line = raw_line.strip()
            if not line or len(line) > 140:
                continue

            detected: tuple[str, int, str, bool] | None = None

            md_match = _MD_HEADING_RE.match(line)
            if md_match:
                level = len(md_match.group(1))
                title = md_match.group(2).strip()
                stype = "chapter" if level == 1 else "section" if level == 2 else "topic"
                detected = (title, level, stype, False)
            elif _CHAPTER_RE.match(line):
                detected = (line, 1, "chapter", False)
            elif _EXERCISE_RE.match(line) and len(line) <= 60:
                detected = (line, 2, "exercise", False)
            elif _EXAMPLE_RE.match(line) and len(line) <= 100:
                detected = (line, 3, "example", False)
            elif _DEF_RE.match(line) and len(line) <= 120:
                detected = (line, 3, "definition", False)
            elif _NUMBERED_HEADING_RE.match(line) and not line.endswith("."):
                num = _NUMBERED_HEADING_RE.match(line).group(1)  # type: ignore[union-attr]
                level = min(num.count(".") + 1, 3)
                stype = "chapter" if level == 1 else "topic" if level == 2 else "subtopic"
                detected = (line, level, stype, True)
            elif _FORMULA_RE.search(line) and 4 <= len(line) <= 90 and "=" in line:
                detected = (line, 3, "formula", True)

            if detected:
                title, level, stype, uncertain = detected
                dedup_key = (title.lower(), page.page_number)
                if dedup_key in seen_titles:
                    continue
                seen_titles.add(dedup_key)
                sections.append(
                    DetectedSection(
                        title=title[:500],
                        level=level,
                        section_type=stype,
                        start_page=page.page_number,
                        end_page=page.page_number,
                        uncertain=uncertain,
                        order_idx=order,
                    )
                )
                order += 1

    # Infer end_page conservatively for consecutive major sections
    for i, sec in enumerate(sections):
        if sec.section_type in {"chapter", "section", "topic"}:
            for nxt in sections[i + 1 :]:
                if nxt.level <= sec.level:
                    sec.end_page = max(sec.start_page, nxt.start_page - 1)
                    break
            else:
                if pages:
                    sec.end_page = pages[-1].page_number

    return sections


def summarize_structure(
    sections: list[DetectedSection], pages: list[ExtractedPage]
) -> dict:
    """Build a concise, factual outline summary strictly from extracted content."""
    chapters = [s.title for s in sections if s.section_type == "chapter"]
    topics = [s.title for s in sections if s.section_type in {"section", "topic", "subtopic"}]
    definitions = [s.title for s in sections if s.section_type == "definition"]
    formulas = [s.title for s in sections if s.section_type == "formula"]
    examples = [s.title for s in sections if s.section_type == "example"]
    tables_count = sum(len(p.tables) for p in pages)

    return {
        "chapters": chapters,
        "topics": topics,
        "definitions_count": len(definitions),
        "formulas_count": len(formulas),
        "examples_count": len(examples),
        "tables_count": tables_count,
        "sections_count": len(sections),
        "has_uncertain_structure": any(s.uncertain for s in sections),
    }
