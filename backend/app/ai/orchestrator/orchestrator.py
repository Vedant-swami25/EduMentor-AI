"""Centralized AI Orchestrator for EduMentorAI Phase 2.

Architecture:
- Nemotron 3 Ultra 550B A55B (nvidia) = PRIMARY REASONING BRAIN
- Mistral (mistral-ocr-4-1, mistral-embed 1024-d, mistral-small-latest) = DOCUMENT & RAG SPECIALIST
- Groq (llama-3.3-70b-versatile) = FAST SUPPORTING SPECIALIST
"""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.orchestrator.context_builder import ContextBuilder
from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.orchestrator.response_validator import ResponseValidator
from app.ai.orchestrator.router import OrchestratorRouter
from app.ai.orchestrator.task_classifier import TaskClassifier, TaskType
from app.ai.orchestrator.usage_tracker import UsageTracker
from app.ai.orchestrator.workflow_manager import WorkflowResult
from app.ai.providers.base_provider import (
    ProviderError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    UsageBudgetExceededError,
)
from app.ai.rag.embedding_service import EmbeddingService
from app.ai.rag.retrieval_service import RetrievalService
from app.ai.teaching.lesson_generator import LessonGenerator
from app.ai.teaching.lesson_planner import AnswerSource, LanguageCode, LearningMode
from app.db.models.teaching import TeachingLesson
from app.db.repositories.learning_events import LearningEventRepository


class EduMentorOrchestrator:
    """Central workflow controller coordinating Nemotron, Mistral, Groq, and RAG."""

    def __init__(
        self,
        session: AsyncSession,
        registry: ProviderRegistry | None = None,
    ) -> None:
        self.session = session
        self.registry = registry or ProviderRegistry()
        self.usage_tracker = UsageTracker(session)
        self.classifier = TaskClassifier()
        self.router = OrchestratorRouter()
        self.validator = ResponseValidator()
        self.embedding_service = EmbeddingService(
            mistral=self.registry.mistral, usage_tracker=self.usage_tracker
        )
        self.retrieval_service = RetrievalService(
            session=session, embedding_service=self.embedding_service
        )
        self.context_builder = ContextBuilder(session, self.retrieval_service)
        self.lesson_generator = LessonGenerator(self.registry, self.usage_tracker)
        self.events = LearningEventRepository(session)

    async def generate_lesson(
        self,
        user_id: UUID,
        topic: str,
        mode: LearningMode = "basic_overview",
        language: LanguageCode = "en",
        document_id: UUID | None = None,
        answer_source: AnswerSource = "general_knowledge",
        exam_details: str | None = None,
    ) -> WorkflowResult:
        providers_used: list[str] = []
        await self.events.record(
            user_id,
            "lesson_requested",
            {"topic": topic, "mode": mode, "language": language, "answer_source": answer_source},
        )

        use_rag = document_id is not None and answer_source in {"document_only", "hybrid"}
        decision = self.router.route(TaskType.LESSON_GENERATION, has_document_context=use_rag)

        try:
            doc_ids = [document_id] if document_id else None
            teaching_ctx, doc_context, citations, grounded = await self.context_builder.build(
                user_id=user_id,
                language=language,
                query=topic,
                document_ids=doc_ids,
                needs_rag=decision.needs_rag,
            )
            if decision.needs_rag:
                providers_used.append("mistral_embed")
                if answer_source == "document_only" and not grounded:
                    return WorkflowResult(
                        success=False,
                        grounded=False,
                        providers_used=providers_used,
                        error="The uploaded document does not contain enough relevant content for this topic.",
                        error_code="INSUFFICIENT_DOCUMENT_CONTEXT",
                    )

            lesson, model_id = await self.lesson_generator.generate(
                topic=topic,
                mode=mode,
                context=teaching_ctx,
                exam_details=exam_details,
                document_context=doc_context or None,
                answer_source=answer_source,
            )
            lesson = self.validator.validate_lesson(lesson)
            providers_used.append(f"nvidia:{model_id}")

            serialized_sources = [c.to_dict() for c in citations]
            record = TeachingLesson(
                user_id=user_id,
                document_id=document_id,
                topic=topic,
                mode=mode,
                language=language,
                answer_source=answer_source,
                exam_details=exam_details,
                lesson_json=lesson.model_dump(),
                sources_json=serialized_sources,
                providers_used_json=providers_used,
                grounded=grounded,
            )
            self.session.add(record)
            await self.session.flush()
            await self.session.refresh(record)

            await self.events.record(
                user_id,
                "lesson_generated",
                {"lesson_id": str(record.id), "topic": topic, "mode": mode, "grounded": grounded},
            )
            return WorkflowResult(
                success=True,
                grounded=grounded,
                providers_used=providers_used,
                data={
                    "lesson_id": str(record.id),
                    "lesson": lesson.model_dump(),
                    "sources": serialized_sources,
                    "mode": mode,
                    "language": language,
                    "answer_source": answer_source,
                    "routing_rationale": decision.rationale,
                },
            )
        except (ProviderNotConfiguredError, UsageBudgetExceededError) as exc:
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code="NOT_CONFIGURED"
                if isinstance(exc, ProviderNotConfiguredError)
                else "BUDGET_EXCEEDED",
            )
        except (ProviderTimeoutError, ProviderRateLimitError, ProviderError) as exc:
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=type(exc).__name__.upper(),
            )
        except ValueError as exc:
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=f"Lesson validation failed: {exc}",
                error_code="VALIDATION_ERROR",
            )

    async def answer_question(
        self,
        user_id: UUID,
        question: str,
        answer_source: AnswerSource = "document_only",
        document_ids: list[UUID] | None = None,
        language: LanguageCode = "en",
    ) -> WorkflowResult:
        providers_used: list[str] = []
        await self.events.record(
            user_id,
            "question_asked",
            {
                "answer_source": answer_source,
                "language": language,
                "document_count": len(document_ids) if document_ids else 0,
            },
        )

        task_type = self.classifier.classify_question(
            question, answer_source, has_documents=bool(document_ids) or answer_source == "document_only"
        )
        decision = self.router.route(task_type)

        try:
            teaching_ctx, doc_context, citations, grounded = await self.context_builder.build(
                user_id=user_id,
                language=language,
                query=question,
                document_ids=document_ids,
                needs_rag=decision.needs_rag,
            )

            if decision.needs_rag:
                providers_used.append("mistral_embed")
                if answer_source == "document_only" and not grounded:
                    return WorkflowResult(
                        success=True,
                        grounded=False,
                        providers_used=providers_used,
                        data={
                            "answer": "Your uploaded material does not contain enough relevant information to answer this question.",
                            "sources": [],
                            "answer_source": answer_source,
                            "language": language,
                            "routing_rationale": decision.rationale,
                        },
                    )

            await self.usage_tracker.check_budget()

            if answer_source == "document_only":
                grounding_note = (
                    "Answer strictly using the provided document excerpts. "
                    "Cite supporting passages as [Source N]. If the answer is not in the excerpts, say so explicitly."
                )
            elif answer_source == "hybrid":
                grounding_note = (
                    "Combine the document excerpts (cite as [Source N]) with general subject knowledge. "
                    "Clearly label which parts come from the uploaded document vs general knowledge."
                )
            else:
                grounding_note = (
                    "Answer using clear educational knowledge tailored to the student profile. "
                    "Do not claim any statement came from an uploaded document."
                )

            system_prompt = (
                "You are EduMentorAI's personalized AI teacher (Nemotron 3 Ultra). "
                f"{grounding_note}"
            )
            prompt = (
                f"STUDENT PROFILE:\n{teaching_ctx.to_prompt_summary()}\n\n"
                + (f"DOCUMENT EXCERPTS:\n{doc_context}\n\n" if doc_context else "")
                + f"STUDENT QUESTION:\n{question}"
            )

            response = await self.registry.nvidia.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3 if answer_source == "document_only" else 0.45,
                max_tokens=1600,
            )
            answer_text = self.validator.validate_answer(response.text)
            providers_used.append(f"nvidia:{response.model}")

            await self.usage_tracker.record(
                provider=response.provider,
                model=response.model,
                task_type=task_type.value,
                usage=response.usage,
                user_id=user_id,
            )

            return WorkflowResult(
                success=True,
                grounded=grounded,
                providers_used=providers_used,
                data={
                    "answer": answer_text,
                    "sources": [c.to_dict() for c in citations],
                    "answer_source": answer_source,
                    "language": language,
                    "routing_rationale": decision.rationale,
                },
            )
        except (ProviderNotConfiguredError, UsageBudgetExceededError) as exc:
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code="NOT_CONFIGURED"
                if isinstance(exc, ProviderNotConfiguredError)
                else "BUDGET_EXCEEDED",
            )
        except (ProviderTimeoutError, ProviderRateLimitError, ProviderError) as exc:
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=type(exc).__name__.upper(),
            )
