"""Validation helpers for orchestrator responses."""
from __future__ import annotations

from app.ai.teaching.lesson_planner import StructuredLesson


class ResponseValidator:
    def validate_lesson(self, lesson: StructuredLesson) -> StructuredLesson:
        if not lesson.lesson_title.strip():
            raise ValueError("Generated lesson is missing a title.")
        if not lesson.main_concepts:
            raise ValueError("Generated lesson must include at least one main concept.")
        if not lesson.summary:
            raise ValueError("Generated lesson must include a summary.")
        return lesson

    def validate_answer(self, text: str) -> str:
        cleaned = (text or "").strip()
        if not cleaned:
            raise ValueError("AI provider returned an empty answer.")
        return cleaned
