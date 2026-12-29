"""Centralized AI Orchestrator for EduMentorAI Phase 2.

Architecture:
- Nemotron 3.5 Super VL 120B A12B (nvidia) = PRIMARY REASONING BRAIN
- Jina AI (jina-embeddings-v5-text-small 1024-d, jina-reranker-v3.5) = EMBEDDINGS & RERANKING
- Groq (qwen/qwen3.8-27b) = FAST SUPPORTING SPECIALIST
"""
from __future__ import annotations

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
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
from app.ai.teaching.lesson_generator import LessonGenerator, LessonLanguageMismatchError
from app.ai.teaching.lesson_planner import (
    AnswerSource,
    LanguageCode,
    LearningMode,
    detect_followup_intent,
)
from app.core.logging import get_logger
from app.db.models.teaching import LessonMessage, TeachingLesson
from app.db.repositories.learning_events import LearningEventRepository

logger = get_logger("ai_orchestrator")


def classify_provider_error_code(exc: ProviderError) -> str:
    """Map typed provider failures to stable, developer-friendly error codes."""
    if isinstance(exc, ProviderNotConfiguredError):
        return "NOT_CONFIGURED"
    if isinstance(exc, ProviderTimeoutError):
        return "PROVIDER_TIMEOUT"
    if isinstance(exc, ProviderRateLimitError):
        return "RATE_LIMIT_EXCEEDED"
    if exc.status_code == 401:
        return "AUTH_ERROR"
    if exc.status_code in (403, 404):
        return "PROVIDER_ACCESS_DENIED"
    if exc.status_code in (400, 422):
        return "INVALID_REQUEST"
    if exc.status_code is not None and exc.status_code >= 500:
        return "PROVIDER_UNAVAILABLE"
    return "PROVIDER_UNAVAILABLE"


class EduMentorOrchestrator:
    """Central workflow controller coordinating Nemotron, Jina AI, Groq, and RAG."""

    def __init__(
        self,
        session: AsyncSession,
        registry: ProviderRegistry | None = None,
        correlation_id: str | None = None,
    ) -> None:
        self.session = session
        self.correlation_id = correlation_id
        self.registry = registry or ProviderRegistry()
        self.usage_tracker = UsageTracker(session)
        self.classifier = TaskClassifier()
        self.router = OrchestratorRouter()
        self.validator = ResponseValidator()
        self.embedding_service = EmbeddingService(
            jina=self.registry.jina, usage_tracker=self.usage_tracker
        )
        self.retrieval_service = RetrievalService(
            session=session,
            embedding_service=self.embedding_service,
            jina=self.registry.jina,
            usage_tracker=self.usage_tracker,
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
        logger.info(
            "lesson_request_received",
            correlation_id=self.correlation_id,
            selected_provider=decision.primary_provider,
            selected_model=self.registry.nvidia.model,
            mode=mode,
            language=language,
            answer_source=answer_source,
            needs_rag=decision.needs_rag,
            has_document_id=document_id is not None,
        )

        try:
            doc_ids = [document_id] if document_id else None
            teaching_ctx, doc_context, citations, grounded = await self.context_builder.build(
                user_id=user_id,
                language=language,
                query=topic,
                document_ids=doc_ids,
                needs_rag=decision.needs_rag,
            )
            logger.info(
                "lesson_context_built",
                correlation_id=self.correlation_id,
                needs_rag=decision.needs_rag,
                grounded=grounded,
                citations_count=len(citations),
            )
            if decision.needs_rag:
                providers_used.append("jina_embed")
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
            logger.info(
                "lesson_validation_passed",
                correlation_id=self.correlation_id,
                model=model_id,
                concepts_count=len(lesson.main_concepts),
            )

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
            try:
                self.session.add(record)
                await self.session.flush()
                await self.session.refresh(record)
                await self.events.record(
                    user_id,
                    "lesson_generated",
                    {"lesson_id": str(record.id), "topic": topic, "mode": mode, "grounded": grounded},
                )
            except SQLAlchemyError as exc:
                await self.session.rollback()
                logger.error(
                    "lesson_persistence_failed",
                    correlation_id=self.correlation_id,
                    error_category="DATABASE_PERSISTENCE_ERROR",
                    error_type=type(exc).__name__,
                )
                return WorkflowResult(
                    success=False,
                    providers_used=providers_used,
                    error="Generated lesson could not be saved.",
                    error_code="DATABASE_PERSISTENCE_ERROR",
                )

            logger.info(
                "lesson_request_succeeded",
                correlation_id=self.correlation_id,
                lesson_id=str(record.id),
                grounded=grounded,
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
            error_category = (
                "NOT_CONFIGURED"
                if isinstance(exc, ProviderNotConfiguredError)
                else "BUDGET_EXCEEDED"
            )
            logger.warning(
                "orchestrator_request_blocked",
                correlation_id=self.correlation_id,
                provider=getattr(exc, "provider", None),
                error_category=error_category,
                status_code=getattr(exc, "status_code", None),
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=error_category,
            )
        except (ProviderTimeoutError, ProviderRateLimitError, ProviderError) as exc:
            err_code = classify_provider_error_code(exc)
            logger.warning(
                "orchestrator_provider_error",
                correlation_id=self.correlation_id,
                provider=exc.provider,
                status_code=exc.status_code,
                error_category=err_code,
                internal_detail=exc.internal_detail,
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=err_code,
            )

        except LessonLanguageMismatchError as exc:
            logger.warning(
                "lesson_language_mismatch",
                correlation_id=self.correlation_id,
                language=language,
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code="LANGUAGE_GENERATION_FAILED",
            )
        except ValidationError as exc:
            logger.warning(
                "lesson_validation_failed",
                correlation_id=self.correlation_id,
                error_category="LESSON_VALIDATION_ERROR",
                error_count=exc.error_count(),
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error="Generated lesson did not match the expected structure.",
                error_code="LESSON_VALIDATION_ERROR",
            )
        except ValueError as exc:
            err_str = str(exc)
            code = (
                "INVALID_AI_RESPONSE"
                if ("json" in err_str.lower() or "choices" in err_str.lower() or "provider response" in err_str.lower())
                else "LESSON_VALIDATION_ERROR"
            )
            logger.warning(
                "lesson_parse_or_validation_failed",
                correlation_id=self.correlation_id,
                error_category=code,
                error=err_str[:300],
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=f"Lesson validation failed: {err_str}",
                error_code=code,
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
                providers_used.append("jina_embed")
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
                "You are EduMentorAI's personalized AI teacher (Nemotron 3.5 Super VL). "
                "Answer the student's question directly and clearly before suggesting any follow-up. "
                "Never respond with only another question when the student asked for an explanation. "
                "If explaining a formula, explain each variable, its meaning, and a short example. "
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
                max_tokens=2048,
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
            error_category = (
                "provider_not_configured"
                if isinstance(exc, ProviderNotConfiguredError)
                else "usage_budget_exceeded"
            )
            logger.warning(
                "orchestrator_request_blocked",
                correlation_id=self.correlation_id,
                provider=getattr(exc, "provider", None),
                error_category=error_category,
                status_code=getattr(exc, "status_code", None),
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code="NOT_CONFIGURED"
                if isinstance(exc, ProviderNotConfiguredError)
                else "BUDGET_EXCEEDED",
            )
        except (ProviderTimeoutError, ProviderRateLimitError, ProviderError) as exc:
            err_code = classify_provider_error_code(exc)
            logger.warning(
                "orchestrator_provider_error",
                correlation_id=self.correlation_id,
                provider=exc.provider,
                status_code=exc.status_code,
                error_category=err_code,
                internal_detail=exc.internal_detail,
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=err_code,
            )

    async def reply_to_lesson(
        self,
        user_id: UUID,
        lesson_id: UUID,
        message: str,
        answer_source: AnswerSource = "hybrid",
        language: LanguageCode = "en",
    ) -> WorkflowResult:
        """Handle persistent conversational follow-ups inside an active lesson."""
        from sqlalchemy import select

        res = await self.session.execute(
            select(TeachingLesson).where(
                TeachingLesson.id == lesson_id,
                TeachingLesson.user_id == user_id,
            )
        )
        lesson = res.scalar_one_or_none()
        if lesson is None:
            return WorkflowResult(
                success=False,
                error="Lesson not found.",
                error_code="LESSON_NOT_FOUND",
            )

        intent = detect_followup_intent(message)
        student_msg = LessonMessage(
            lesson_id=lesson.id,
            user_id=user_id,
            role="student",
            intent=intent,
            content=message.strip(),
            sources_json=[],
            grounded=False,
        )
        self.session.add(student_msg)
        await self.session.flush()
        await self.session.refresh(student_msg)

        providers_used: list[str] = []
        use_rag = lesson.document_id is not None and answer_source in {"document_only", "hybrid"}

        intent_instruction_map = {
            "simpler_explanation": (
                "The student did not fully understand. Re-explain simply using everyday analogies "
                "and shorter sentences. Do NOT repeat the exact same wording."
            ),
            "example_request": (
                "Give a clear step-by-step worked example illustrating the concept. Show every step."
            ),
            "practice_question": (
                "Generate ONE appropriate practice question with clear difficulty for the student's level."
            ),
            "summary_request": (
                "Provide a concise bullet-point summary of the key ideas, definitions, and formulas."
            ),
            "doubt": (
                "Answer the student's doubt directly and clearly with explanation and an example if helpful. "
                "Do NOT respond with only another question."
            ),
        }

        try:
            doc_ids = [lesson.document_id] if lesson.document_id else None
            rag_query = (
                message
                if answer_source == "document_only" or intent == "doubt"
                else f"{lesson.topic} {message}"
            )
            teaching_ctx, doc_context, citations, grounded = await self.context_builder.build(
                user_id=user_id,
                language=language,
                query=rag_query,
                document_ids=doc_ids,
                needs_rag=use_rag,
            )
            if use_rag:
                providers_used.append("jina_embed")
                if answer_source == "document_only" and not grounded:
                    missing_text = (
                        "Your uploaded document does not contain enough relevant information "
                        "to answer this follow-up question."
                    )
                    teacher_msg = LessonMessage(
                        lesson_id=lesson.id,
                        user_id=user_id,
                        role="teacher",
                        intent=intent,
                        content=missing_text,
                        sources_json=[],
                        grounded=False,
                    )
                    self.session.add(teacher_msg)
                    await self.session.flush()
                    await self.session.refresh(teacher_msg)
                    return WorkflowResult(
                        success=True,
                        grounded=False,
                        providers_used=providers_used,
                        data={
                            "student_message_id": str(student_msg.id),
                            "teacher_message": {
                                "id": str(teacher_msg.id),
                                "lesson_id": str(teacher_msg.lesson_id),
                                "role": teacher_msg.role,
                                "intent": teacher_msg.intent,
                                "content": teacher_msg.content,
                                "sources_json": [],
                                "grounded": False,
                                "created_at": teacher_msg.created_at.isoformat(),
                            },
                        },
                    )

            history_rows = list(
                (
                    await self.session.execute(
                        select(LessonMessage)
                        .where(LessonMessage.lesson_id == lesson.id)
                        .order_by(LessonMessage.created_at.desc())
                        .limit(8)
                    )
                )
                .scalars()
                .all()
            )
            history_rows.reverse()
            history_text = "\n".join(
                f"{m.role.upper()}: {m.content[:400]}" for m in history_rows[:-1]
            )

            await self.usage_tracker.check_budget()
            lesson_title = (lesson.lesson_json or {}).get("lesson_title") or lesson.topic
            system_prompt = (
                "You are EduMentorAI's personalized AI teacher (Nemotron 3.5 Super VL). "
                "Do NOT generate a full new lesson for a follow-up turn. "
                f"{intent_instruction_map.get(intent, intent_instruction_map['doubt'])} "
                "Cite document excerpts as [Source N] when used, and clearly distinguish "
                "document-supported points from supplementary general explanation."
            )
            prompt = (
                f"ACTIVE LESSON: {lesson_title} (mode={lesson.mode})\n"
                f"STUDENT PROFILE:\n{teaching_ctx.to_prompt_summary()}\n\n"
                + (f"RECENT CONVERSATION:\n{history_text}\n\n" if history_text else "")
                + (f"DOCUMENT EXCERPTS:\n{doc_context}\n\n" if doc_context else "")
                + f"STUDENT FOLLOW-UP ({intent}):\n{message}"
            )
            response = await self.registry.nvidia.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.35 if intent == "doubt" else 0.45,
                max_tokens=1800,
            )
            reply_text = self.validator.validate_answer(response.text)
            providers_used.append(f"nvidia:{response.model}")

            await self.usage_tracker.record(
                provider=response.provider,
                model=response.model,
                task_type=f"lesson_followup_{intent}",
                usage=response.usage,
                user_id=user_id,
            )
            serialized_sources = [c.to_dict() for c in citations]
            teacher_msg = LessonMessage(
                lesson_id=lesson.id,
                user_id=user_id,
                role="teacher",
                intent=intent,
                content=reply_text,
                sources_json=serialized_sources,
                grounded=grounded,
            )
            self.session.add(teacher_msg)
            await self.session.flush()
            await self.session.refresh(teacher_msg)

            await self.events.record(
                user_id,
                "lesson_followup_answered",
                {"lesson_id": str(lesson.id), "intent": intent, "grounded": grounded},
            )
            return WorkflowResult(
                success=True,
                grounded=grounded,
                providers_used=providers_used,
                data={
                    "student_message_id": str(student_msg.id),
                    "teacher_message": {
                        "id": str(teacher_msg.id),
                        "lesson_id": str(teacher_msg.lesson_id),
                        "role": teacher_msg.role,
                        "intent": teacher_msg.intent,
                        "content": teacher_msg.content,
                        "sources_json": serialized_sources,
                        "grounded": grounded,
                        "created_at": teacher_msg.created_at.isoformat(),
                    },
                },
            )
        except (ProviderNotConfiguredError, UsageBudgetExceededError) as exc:
            code = (
                "NOT_CONFIGURED"
                if isinstance(exc, ProviderNotConfiguredError)
                else "BUDGET_EXCEEDED"
            )
            student_msg.error_code = code
            await self.session.flush()
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=code,
                data={"student_message_id": str(student_msg.id), "intent": intent},
            )
        except (ProviderTimeoutError, ProviderRateLimitError, ProviderError) as exc:
            err_code = classify_provider_error_code(exc)
            student_msg.error_code = err_code
            await self.session.flush()
            logger.warning(
                "lesson_followup_provider_error",
                correlation_id=self.correlation_id,
                provider=exc.provider,
                status_code=exc.status_code,
                error_category=err_code,
                internal_detail=exc.internal_detail,
            )
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code=err_code,
                data={"student_message_id": str(student_msg.id), "intent": intent},
            )
        except ValueError as exc:
            student_msg.error_code = "INVALID_AI_RESPONSE"
            await self.session.flush()
            return WorkflowResult(
                success=False,
                providers_used=providers_used,
                error=str(exc),
                error_code="INVALID_AI_RESPONSE",
                data={"student_message_id": str(student_msg.id), "intent": intent},
            )
