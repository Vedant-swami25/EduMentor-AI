"""Structured lesson generation & validation using Nemotron 3.5 Super VL."""
from __future__ import annotations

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
        response = await self.registry.nvidia.generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=0.45 if mode == "basic_overview" else 0.35,
            max_tokens=4096,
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
        lesson = StructuredLesson.model_validate(parsed)
        return lesson, response.model
