"""Source citation formatting keeping document-grounded references distinguishable."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.ai.rag.vector_store import RetrievedChunk


@dataclass
class Citation:
    source_number: int
    document_id: str
    document_title: str
    page_number: int
    section_title: str | None
    similarity: float
    excerpt: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_number": self.source_number,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "page_number": self.page_number,
            "section_title": self.section_title,
            "similarity": self.similarity,
            "excerpt": self.excerpt,
        }


def build_citations_and_context(
    chunks: list[RetrievedChunk], max_chars: int = 10000
) -> tuple[str, list[Citation]]:
    citations: list[Citation] = []
    blocks: list[str] = []
    used_chars = 0

    for idx, chunk in enumerate(chunks, start=1):
        sec_title = chunk.metadata.get("section_title")
        header = (
            f"[Source {idx}] Document: {chunk.document_title} | "
            f"Page: {chunk.page_number}"
            + (f" | Section: {sec_title}" if sec_title else "")
        )
        block = f"{header}\n{chunk.content}"
        if blocks and used_chars + len(block) > max_chars:
            break
        blocks.append(block)
        used_chars += len(block)
        citations.append(
            Citation(
                source_number=idx,
                document_id=str(chunk.document_id),
                document_title=chunk.document_title,
                page_number=chunk.page_number,
                section_title=sec_title,
                similarity=chunk.similarity,
                excerpt=chunk.content[:280].replace("\n", " ").strip(),
            )
        )

    return "\n\n---\n\n".join(blocks), citations
