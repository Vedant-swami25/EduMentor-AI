"""Deterministic task classification for AI Orchestrator routing."""
from enum import Enum


class TaskType(str, Enum):
    LESSON_GENERATION = "lesson_generation"
    DOCUMENT_QA = "document_qa"
    GENERAL_QA = "general_qa"
    HYBRID_QA = "hybrid_qa"
    DOCUMENT_OCR = "document_ocr"
    DOCUMENT_EMBEDDING = "document_embedding"
    DOCUMENT_STRUCTURE = "document_structure"
    FAST_CLASSIFICATION = "fast_classification"
    QUERY_REWRITE = "query_rewrite"


class TaskClassifier:
    """Classifies student requests into explicit orchestrator task types."""

    def classify_question(
        self,
        question: str,
        answer_source: str,
        has_documents: bool,
    ) -> TaskType:
        if answer_source == "document_only" and has_documents:
            return TaskType.DOCUMENT_QA
        if answer_source == "hybrid" and has_documents:
            return TaskType.HYBRID_QA
        return TaskType.GENERAL_QA

    def classify_intent_fast(self, text: str) -> str:
        lower = text.strip().lower()
        if any(kw in lower for kw in ("summary", "summarize", "overview", "recap")):
            return "summary"
        if any(kw in lower for kw in ("formula", "equation", "derive")):
            return "formula"
        if any(kw in lower for kw in ("example", "illustrate", "real world")):
            return "example"
        if any(kw in lower for kw in ("exam", "marks", "important question", "board")):
            return "exam"
        return "explanation"
