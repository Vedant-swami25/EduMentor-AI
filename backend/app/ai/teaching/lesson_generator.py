"""Structured lesson generation & validation using Nemotron 3.5 Super VL."""
from __future__ import annotations

import re

from pydantic import ValidationError

from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.providers.base_provider import extract_json_object
from app.ai.teaching.lesson_planner import (
    AnswerSource,
    LearningMode,
    StructuredLesson,
    build_lesson_prompts,
)
from app.ai.teaching.teaching_context import TeachingContext

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


class LessonLanguageMismatchError(Exception):
    """Raised when generated notes fail to match the requested script/language."""


def is_lesson_in_expected_language(lesson: StructuredLesson, language: str) -> bool:
    """Verify Devanagari script presence for Hindi, Marathi, and Hinglish notes."""
    lang = (language or "en").lower().strip()
    if lang not in {"hi", "mr", "hinglish"}:
        return True

    sample_parts = [
        lesson.lesson_title,
        lesson.introduction,
        lesson.simple_explanation,
        " ".join(lesson.summary),
        " ".join(c.title + " " + c.explanation for c in lesson.main_concepts[:3]),
    ]
    sample = " ".join(p for p in sample_parts if p).strip()
    deva_count = len(_DEVANAGARI_RE.findall(sample))
    latin_count = len(_LATIN_RE.findall(sample))
    total_alpha = deva_count + latin_count
    if total_alpha == 0:
        return False

    if lang in {"hi", "mr"}:
        # Pure Hindi/Marathi must contain substantial Devanagari (allowing English tech terms)
        return deva_count >= 25 and (deva_count / total_alpha) >= 0.35

    # Hinglish dual-script: must include meaningful Devanagari Hindi expressions
    return deva_count >= 15 and (deva_count / total_alpha) >= 0.15


class LessonGenerator:
    def __init__(
        self,
        registry: ProviderRegistry,
        usage_tracker: UsageTracker,
    ) -> None:
        self.registry = registry
        self.usage_tracker = usage_tracker

    async def generate(
        self,
        topic: str,
        mode: LearningMode,
        context: TeachingContext,
        exam_details: str | None = None,
        document_context: str | None = None,
        answer_source: AnswerSource = "general_knowledge",
    ) -> tuple[StructuredLesson, str]:
        await self.usage_tracker.check_budget()

        system_prompt, user_prompt = build_lesson_prompts(
            topic=topic,
            mode=mode,
            context=context,
            exam_details=exam_details,
            document_context=document_context,
            answer_source=answer_source,
        )

        last_validation_err: ValidationError | None = None
        max_tokens = 5600 if context.language in {"hi", "mr", "hinglish"} else 4096
        retry_reason = ""
        for attempt in range(2):
            prompt = user_prompt if attempt == 0 else f"{user_prompt}\n\n{retry_reason}"
            response = await self.registry.nvidia.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=(0.45 if mode == "basic_overview" else 0.35) if attempt == 0 else 0.2,
                max_tokens=max_tokens,
                json_mode=True,
            )
            await self.usage_tracker.record(
                provider=response.provider,
                model=response.model,
                task_type="lesson_generation",
                usage=response.usage,
                user_id=context.user_id,
            )

            parsed = extract_json_object(response.text)
            try:
                lesson = StructuredLesson.model_validate(parsed)
            except ValidationError as exc:
                last_validation_err = exc
                missing = ", ".join(str(e["loc"][0]) for e in exc.errors() if e.get("loc"))
                retry_reason = (
                    f"CRITICAL CORRECTION: Your previous JSON omitted or malformed required keys "
                    f"({missing}). Return a concise, complete JSON object containing EVERY key "
                    f"(including main_concepts, summary, and suggested_next_topic) strictly in "
                    f"{context.language_instruction}."
                )
                continue

            if is_lesson_in_expected_language(lesson, context.language):
                return lesson, response.model

            retry_reason = (
                f"CRITICAL CORRECTION: Your previous output was NOT written in the required "
                f"language/script ({context.language_instruction}). Regenerate the ENTIRE JSON "
                f"object in the exact requested language and Devanagari script. Do NOT answer in English."
            )

        if last_validation_err is not None:
            raise last_validation_err

        lang_label = {"hi": "Hindi", "mr": "Marathi", "hinglish": "Hinglish"}.get(
            context.language, context.language
        )
        raise LessonLanguageMismatchError(
            f"Could not generate study notes in {lang_label}. Please try again."
        )
