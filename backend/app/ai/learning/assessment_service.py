"""Assessment Service: server-enforced unlock rules, idempotent submission,
server-side scoring (NEVER trusts client scores), and concept-level breakdown.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.learning.answer_evaluator import AnswerEvaluator
from app.ai.learning.checkpoint_builder import get_lesson_checkpoint_completion
from app.ai.learning.learning_state_service import LearningStateService
from app.ai.learning.question_generator import QuestionGenerator
from app.db.models.phase4 import (
    Assessment,
    AssessmentQuestion,
    AssessmentResult,
    AssessmentSubmission,
)
from app.db.models.teaching import TeachingLesson
from app.db.repositories.learning_events import LearningEventRepository
from app.db.repositories.student_profiles import StudentProfileRepository


class AssessmentLockedError(PermissionError):
    """Raised when a student tries to start/submit a locked assessment."""


class AssessmentService:
    def __init__(
        self,
        session: AsyncSession,
        evaluator: AnswerEvaluator | None = None,
        generator: QuestionGenerator | None = None,
    ) -> None:
        self.session = session
        self.evaluator = evaluator or AnswerEvaluator()
        self.generator = generator or QuestionGenerator()
        self.state_service = LearningStateService(session)
        self.events = LearningEventRepository(session)

    async def check_unlock(
        self, user_id: UUID, lesson: TeachingLesson | None
    ) -> tuple[bool, str]:
        """Server-side unlock check: lesson completed + all required checkpoints attempted."""
        if lesson is None:
            return True, "Standalone practice assessment is unlocked."
        if not lesson.completed:
            return False, "Complete the lesson first to unlock this assessment."
        attempted, total_req = await get_lesson_checkpoint_completion(
            self.session, user_id, lesson.id
        )
        if total_req > 0 and attempted < total_req:
            return (
                False,
                f"Attempt all required checkpoints first ({attempted}/{total_req} attempted).",
            )
        return True, "Lesson completed and required checkpoints attempted."

    async def create_assessment(
        self,
        *,
        user_id: UUID,
        topic: str,
        assessment_type: str = "topic",
        difficulty: str = "medium",
        lesson_id: UUID | None = None,
        subject_code: str | None = None,
        question_count: int = 5,
        marks_per_question: int = 2,
        time_limit_minutes: int | None = None,
        language: str = "en",
    ) -> Assessment:
        lesson: TeachingLesson | None = None
        if lesson_id is not None:
            lesson = (
                await self.session.execute(
                    select(TeachingLesson).where(
                        TeachingLesson.id == lesson_id,
                        TeachingLesson.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if lesson is None:
                raise LookupError("Lesson not found.")

        unlocked, reason = await self.check_unlock(user_id, lesson)

        profile = await StudentProfileRepository(self.session).get_by_user_id(user_id)
        edu_level = profile.education_level.value if profile else "others"
        board = profile.board.value if (profile and profile.board) else None
        mode = lesson.mode if lesson else "basic_overview"

        questions = await self.generator.generate_for_assessment(
            topic=topic,
            education_level=edu_level,
            board=board,
            learning_mode=mode,
            difficulty=difficulty,
            language=language,
            lesson_json=lesson.lesson_json if lesson else None,
            count=question_count,
            marks_per_question=marks_per_question,
        )
        for q in questions:
            q.marks = float(max(1, min(5, int(marks_per_question))))
        total_marks = round(sum(q.marks for q in questions), 2)

        assessment = Assessment(
            user_id=user_id,
            lesson_id=lesson_id,
            subject_code=subject_code,
            topic=topic[:300],
            assessment_type=assessment_type,
            difficulty=difficulty,
            learning_mode=mode,
            language=language,
            total_marks=total_marks,
            time_limit_minutes=time_limit_minutes,
            unlocked=unlocked,
            unlock_reason=reason,
            status="available" if unlocked else "locked",
        )
        self.session.add(assessment)
        await self.session.flush()

        for idx, q in enumerate(questions):
            self.session.add(
                AssessmentQuestion(
                    assessment_id=assessment.id,
                    order_idx=idx,
                    concept_label=q.concept_label[:200],
                    question_type=q.question_type,
                    question_text=q.question_text,
                    options_json=q.options,
                    expected_answer=q.expected_answer,
                    rubric=q.rubric,
                    tolerance=q.tolerance,
                    marks=q.marks,
                )
            )
        await self.session.flush()
        await self.session.refresh(assessment)
        return assessment

    async def start_assessment(self, user_id: UUID, assessment_id: UUID) -> Assessment:
        assessment = (
            await self.session.execute(
                select(Assessment).where(
                    Assessment.id == assessment_id, Assessment.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if assessment is None:
            raise LookupError("Assessment not found.")

        # Re-verify unlock live against Neon database (never trust stale UI!)
        lesson = None
        if assessment.lesson_id is not None:
            lesson = (
                await self.session.execute(
                    select(TeachingLesson).where(TeachingLesson.id == assessment.lesson_id)
                )
            ).scalar_one_or_none()
        unlocked, reason = await self.check_unlock(user_id, lesson)
        assessment.unlocked = unlocked
        assessment.unlock_reason = reason
        if not unlocked:
            assessment.status = "locked"
            await self.session.flush()
            raise AssessmentLockedError(reason)

        if assessment.status in {"locked", "available"}:
            assessment.status = "in_progress"
            assessment.started_at = datetime.now(timezone.utc)
        await self.session.flush()
        return assessment

    async def submit_and_evaluate(
        self,
        *,
        user_id: UUID,
        assessment_id: UUID,
        answers: dict[str, str],
        idempotency_key: str,
    ) -> tuple[AssessmentResult, bool]:
        """Idempotent server-scored submission. Returns ``(result, was_duplicate)``."""
        assessment = (
            await self.session.execute(
                select(Assessment).where(
                    Assessment.id == assessment_id, Assessment.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if assessment is None:
            raise LookupError("Assessment not found.")

        # Duplicate / idempotency check
        existing_sub = (
            await self.session.execute(
                select(AssessmentSubmission).where(
                    AssessmentSubmission.assessment_id == assessment_id,
                    AssessmentSubmission.user_id == user_id,
                    AssessmentSubmission.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing_sub is not None:
            existing_res = (
                await self.session.execute(
                    select(AssessmentResult).where(
                        AssessmentResult.submission_id == existing_sub.id
                    )
                )
            ).scalar_one()
            return existing_res, True

        # Enforce unlock rules on submission too!
        lesson = None
        if assessment.lesson_id is not None:
            lesson = (
                await self.session.execute(
                    select(TeachingLesson).where(TeachingLesson.id == assessment.lesson_id)
                )
            ).scalar_one_or_none()
        unlocked, reason = await self.check_unlock(user_id, lesson)
        if not unlocked:
            raise AssessmentLockedError(reason)

        sub = AssessmentSubmission(
            assessment_id=assessment_id,
            user_id=user_id,
            idempotency_key=idempotency_key,
            answers_json=answers,
        )
        self.session.add(sub)
        await self.session.flush()

        questions = list(
            (
                await self.session.execute(
                    select(AssessmentQuestion)
                    .where(AssessmentQuestion.assessment_id == assessment_id)
                    .order_by(AssessmentQuestion.order_idx)
                )
            )
            .scalars()
            .all()
        )

        total_score = 0.0
        max_score = 0.0
        correct_n = partial_n = incorrect_n = 0
        reviews: list[dict] = []
        concept_stats: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])

        for q in questions:
            stu_ans = str(answers.get(str(q.id), ""))
            ev = await self.evaluator.evaluate(
                question=q.question_text,
                question_type=q.question_type,
                student_answer=stu_ans,
                expected_answer=q.expected_answer,
                max_score=q.marks,
                tolerance=q.tolerance,
                evaluation_criteria=q.rubric,
                language=assessment.language,
            )
            total_score += ev.score
            max_score += q.marks
            concept_stats[q.concept_label][0] += ev.score
            concept_stats[q.concept_label][1] += q.marks

            if ev.correctness_status == "correct":
                correct_n += 1
            elif ev.correctness_status == "partial":
                partial_n += 1
            else:
                incorrect_n += 1

            reviews.append(
                {
                    "question_id": str(q.id),
                    "question_text": q.question_text,
                    "concept_label": q.concept_label,
                    "question_type": q.question_type,
                    "student_answer": stu_ans,
                    "expected_answer": q.expected_answer,
                    "marks_awarded": ev.score,
                    "max_marks": q.marks,
                    "correctness_status": ev.correctness_status,
                    "feedback": ev.feedback,
                    "explanation": ev.correct_explanation,
                    "rubric": q.rubric,
                    "missing_concepts": ev.missing_concepts,
                }
            )

            await self.state_service.record_event(
                user_id=user_id,
                concept_id=q.concept_id,
                concept_label=q.concept_label,
                subject_code=assessment.subject_code,
                source_type="assessment",
                score=ev.score,
                max_score=q.marks,
                correctness_status=ev.correctness_status,
                difficulty=assessment.difficulty,
                metadata={"assessment_id": str(assessment_id)},
            )

        pct = round((total_score / max_score) * 100.0, 1) if max_score > 0 else 0.0
        breakdown = {
            c: {
                "score": round(vals[0], 2),
                "max_score": round(vals[1], 2),
                "percentage": round((vals[0] / vals[1]) * 100.0, 1) if vals[1] > 0 else 0.0,
            }
            for c, vals in concept_stats.items()
        }
        strong = [c for c, v in breakdown.items() if v["percentage"] >= 75.0]
        weak = [c for c, v in breakdown.items() if v["percentage"] < 60.0]
        recs = [f"Revisit '{c}' with an alternative explanation in Teaching Room." for c in weak]
        if not recs and pct < 100.0:
            recs.append("Review partially correct responses to sharpen details.")
        elif not recs:
            recs.append("Excellent work! Ready for the next topic or harder difficulty.")

        result = AssessmentResult(
            submission_id=sub.id,
            assessment_id=assessment_id,
            user_id=user_id,
            total_score=round(total_score, 2),
            max_score=round(max_score, 2),
            percentage=pct,
            correct_count=correct_n,
            partial_count=partial_n,
            incorrect_count=incorrect_n,
            concept_breakdown_json=breakdown,
            strong_concepts_json=strong,
            weak_concepts_json=weak,
            recommendations_json=recs,
            question_reviews_json=reviews,
        )
        self.session.add(result)

        assessment.status = "evaluated"
        assessment.submitted_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(result)

        await self.events.record(
            user_id,
            "assessment_evaluated",
            {
                "assessment_id": str(assessment_id),
                "percentage": pct,
                "strong": strong,
                "weak": weak,
            },
        )
        return result, False
