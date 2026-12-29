"""Phase 4 authenticated Interactive Learning, Evaluation, Recovery & Mastery APIs."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.learning.answer_evaluator import AnswerEvaluator
from app.ai.learning.checkpoint_builder import generate_lesson_checkpoints
from app.ai.learning.learning_state_service import LearningStateService
from app.ai.learning.misconception_detector import MisconceptionDetector
from app.ai.learning.recovery_engine import MAX_RECOVERY_ATTEMPTS, RecoveryEngine
from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models.phase4 import (
    AnswerEvaluation,
    LearningCheckpoint,
    MisconceptionRecord,
    RecoveryAttempt,
    RecoverySession,
    StudentResponse,
)
from app.db.models.teaching import TeachingLesson
from app.db.models.user import User
from app.db.repositories.learning_events import LearningEventRepository
from app.schemas.phase4 import (
    CheckpointPublicResponse,
    StandaloneEvaluateRequest,
    SubmitCheckpointRequest,
    SubmitRecoveryAttemptRequest,
)

router = APIRouter(tags=["interactive-learning"])


# ─── Checkpoints ──────────────────────────────────────

@router.post("/learning/checkpoints/{lesson_id}/generate", response_model=list[CheckpointPublicResponse])
async def create_or_get_checkpoints(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[CheckpointPublicResponse]:
    lesson = (
        await session.execute(
            select(TeachingLesson).where(
                TeachingLesson.id == lesson_id,
                TeachingLesson.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    rows = await generate_lesson_checkpoints(session, lesson)
    return [CheckpointPublicResponse.model_validate(r) for r in rows]


@router.get("/learning/checkpoints", response_model=list[CheckpointPublicResponse])
async def list_checkpoints(
    lesson_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[CheckpointPublicResponse]:
    rows = (
        await session.execute(
            select(LearningCheckpoint)
            .where(
                LearningCheckpoint.lesson_id == lesson_id,
                LearningCheckpoint.user_id == current_user.id,
            )
            .order_by(LearningCheckpoint.order_idx)
        )
    ).scalars().all()
    if not rows:
        return []

    cp_ids = [r.id for r in rows]
    responses = (
        await session.execute(
            select(StudentResponse)
            .where(
                StudentResponse.checkpoint_id.in_(cp_ids),
                StudentResponse.user_id == current_user.id,
            )
            .order_by(StudentResponse.attempt_number.desc(), StudentResponse.created_at.desc())
        )
    ).scalars().all()
    latest_resp: dict[UUID, StudentResponse] = {}
    for resp in responses:
        if resp.checkpoint_id not in latest_resp:
            latest_resp[resp.checkpoint_id] = resp

    eval_by_resp: dict[UUID, AnswerEvaluation] = {}
    if latest_resp:
        evals = (
            await session.execute(
                select(AnswerEvaluation).where(
                    AnswerEvaluation.response_id.in_([r.id for r in latest_resp.values()])
                )
            )
        ).scalars().all()
        eval_by_resp = {e.response_id: e for e in evals}

    result: list[CheckpointPublicResponse] = []
    for r in rows:
        item = CheckpointPublicResponse.model_validate(r)
        resp = latest_resp.get(r.id)
        if resp is not None:
            ev = eval_by_resp.get(resp.id)
            item.answered = True
            item.latest_answer = resp.answer_text
            if ev is not None:
                item.correctness_status = ev.correctness_status
                item.feedback = ev.feedback
                item.correct_explanation = ev.correct_explanation or r.evaluation_criteria
        result.append(item)
    return result


# ─── Submit Checkpoint Response (Teach -> Ask -> Evaluate -> Misconception -> Recovery) ──

@router.post("/learning/responses")
async def submit_checkpoint_response(
    payload: SubmitCheckpointRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    cp = (
        await session.execute(
            select(LearningCheckpoint).where(
                LearningCheckpoint.id == payload.checkpoint_id,
                LearningCheckpoint.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if cp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checkpoint not found.")

    if payload.prevent_duplicate:
        existing_resp = (
            await session.execute(
                select(StudentResponse)
                .where(
                    StudentResponse.checkpoint_id == cp.id,
                    StudentResponse.user_id == current_user.id,
                )
                .order_by(StudentResponse.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing_resp is not None:
            existing_eval = (
                await session.execute(
                    select(AnswerEvaluation)
                    .where(AnswerEvaluation.response_id == existing_resp.id)
                    .limit(1)
                )
            ).scalar_one_or_none()
            if existing_eval is not None:
                return {
                    "response_id": str(existing_resp.id),
                    "attempt_number": existing_resp.attempt_number,
                    "is_duplicate": True,
                    "evaluation": {
                        "score": existing_eval.score,
                        "max_score": existing_eval.max_score,
                        "correctness_status": existing_eval.correctness_status,
                        "feedback": existing_eval.feedback,
                        "correct_explanation": existing_eval.correct_explanation
                        or cp.evaluation_criteria,
                        "missing_concepts": list(existing_eval.missing_concepts_json or []),
                        "error_category": existing_eval.error_category,
                        "suggested_next_action": existing_eval.suggested_next_action,
                        "evaluation_method": existing_eval.evaluation_method,
                    },
                    "misconception": None,
                    "recovery": None,
                }

    prior_count = int(
        (
            await session.execute(
                select(func.count(StudentResponse.id)).where(
                    StudentResponse.checkpoint_id == cp.id,
                    StudentResponse.user_id == current_user.id,
                )
            )
        ).scalar_one()
    )

    response_row = StudentResponse(
        checkpoint_id=cp.id,
        user_id=current_user.id,
        answer_text=payload.answer_text,
        attempt_number=prior_count + 1,
        language=payload.language,
    )
    session.add(response_row)
    await session.flush()

    evaluator = AnswerEvaluator()
    eval_out = await evaluator.evaluate(
        question=cp.question,
        question_type=cp.question_type,
        student_answer=payload.answer_text,
        expected_answer=cp.expected_answer,
        max_score=cp.max_marks,
        tolerance=cp.tolerance,
        evaluation_criteria=cp.evaluation_criteria,
        language=payload.language,
    )

    eval_row = AnswerEvaluation(
        response_id=response_row.id,
        checkpoint_id=cp.id,
        user_id=current_user.id,
        score=eval_out.score,
        max_score=eval_out.max_score,
        correctness_status=eval_out.correctness_status,
        feedback=eval_out.feedback,
        correct_explanation=eval_out.correct_explanation or cp.evaluation_criteria,
        missing_concepts_json=eval_out.missing_concepts,
        error_category=eval_out.error_category,
        suggested_next_action=eval_out.suggested_next_action,
        evaluation_method=eval_out.evaluation_method,
        rubric_json=eval_out.rubric,
    )
    session.add(eval_row)
    await session.flush()

    # Record multi-signal concept evidence (never marks mastered on 1 try!)
    state_svc = LearningStateService(session)
    await state_svc.record_event(
        user_id=current_user.id,
        concept_id=cp.concept_id,
        concept_label=cp.concept_label,
        source_type="checkpoint",
        score=eval_out.score,
        max_score=eval_out.max_score,
        correctness_status=eval_out.correctness_status,
        difficulty=cp.difficulty,
        metadata={"checkpoint_id": str(cp.id), "attempt": response_row.attempt_number},
    )

    # Misconception detection & adaptive recovery start when NOT correct
    misconception_payload = None
    recovery_payload = None
    if eval_out.correctness_status != "correct":
        diag = MisconceptionDetector().analyze(
            question=cp.question,
            question_type=cp.question_type,
            concept_label=cp.concept_label,
            student_answer=payload.answer_text,
            expected_answer=cp.expected_answer,
            evaluation=eval_out,
        )
        if diag is not None:
            m_row = MisconceptionRecord(
                user_id=current_user.id,
                evaluation_id=eval_row.id,
                concept_id=cp.concept_id,
                concept_label=cp.concept_label,
                student_answer=payload.answer_text,
                expected_answer=cp.expected_answer,
                error_category=diag.error_category,
                description=diag.description,
                confidence_score=diag.confidence_score,
                confidence_level=diag.confidence_level,
                evidence=diag.evidence,
                clarifying_question=diag.clarifying_question,
                recommended_strategy=diag.recommended_strategy,
            )
            session.add(m_row)
            await session.flush()
            misconception_payload = {
                "id": str(m_row.id),
                "error_category": m_row.error_category,
                "description": m_row.description,
                "confidence_score": m_row.confidence_score,
                "confidence_level": m_row.confidence_level,
                "clarifying_question": m_row.clarifying_question,
                "recommended_strategy": m_row.recommended_strategy,
            }

        # Reuse active recovery session or open a new one (max 3 attempts)
        rec_session = (
            await session.execute(
                select(RecoverySession)
                .where(
                    RecoverySession.checkpoint_id == cp.id,
                    RecoverySession.user_id == current_user.id,
                    RecoverySession.status == "active",
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if rec_session is None:
            rec_session = RecoverySession(
                user_id=current_user.id,
                checkpoint_id=cp.id,
                concept_id=cp.concept_id,
                concept_label=cp.concept_label,
                status="active",
                attempts_count=0,
                max_attempts=MAX_RECOVERY_ATTEMPTS,
                strategies_used_json=[],
            )
            session.add(rec_session)
            await session.flush()

        if rec_session.attempts_count < rec_session.max_attempts:
            rec_engine = RecoveryEngine()
            used = list(rec_session.strategies_used_json or [])
            content = await rec_engine.build_recovery(
                concept_label=cp.concept_label,
                original_question=cp.question,
                expected_answer=cp.expected_answer,
                student_answer=payload.answer_text,
                misconception_desc=diag.description if diag else eval_out.feedback,
                strategies_used=used,
                preferred_strategy=diag.recommended_strategy if diag else None,
                language=payload.language,
            )
            used.append(content.strategy)
            rec_session.attempts_count += 1
            rec_session.strategies_used_json = used
            attempt = RecoveryAttempt(
                session_id=rec_session.id,
                attempt_number=rec_session.attempts_count,
                strategy=content.strategy,
                alternative_explanation=content.alternative_explanation,
                recovery_question=content.recovery_question,
                expected_answer=content.expected_answer,
            )
            session.add(attempt)
            await session.flush()
            recovery_payload = {
                "session_id": str(rec_session.id),
                "attempt_id": str(attempt.id),
                "attempt_number": attempt.attempt_number,
                "max_attempts": rec_session.max_attempts,
                "strategy": attempt.strategy,
                "alternative_explanation": attempt.alternative_explanation,
                "recovery_question": attempt.recovery_question,
                "status": rec_session.status,
            }

    return {
        "response_id": str(response_row.id),
        "attempt_number": response_row.attempt_number,
        "evaluation": {
            "score": eval_out.score,
            "max_score": eval_out.max_score,
            "correctness_status": eval_out.correctness_status,
            "feedback": eval_out.feedback,
            "correct_explanation": eval_out.correct_explanation,
            "missing_concepts": eval_out.missing_concepts,
            "error_category": eval_out.error_category,
            "suggested_next_action": eval_out.suggested_next_action,
            "evaluation_method": eval_out.evaluation_method,
        },
        "misconception": misconception_payload,
        "recovery": recovery_payload,
    }


@router.post("/learning/evaluate")
async def evaluate_standalone(
    payload: StandaloneEvaluateRequest,
    _current_user: User = Depends(get_current_user),
) -> dict:
    out = await AnswerEvaluator().evaluate(
        question=payload.question,
        question_type=payload.question_type,
        student_answer=payload.student_answer,
        expected_answer=payload.expected_answer,
        max_score=payload.max_score,
        tolerance=payload.tolerance,
        language=payload.language,
    )
    return {
        "score": out.score,
        "max_score": out.max_score,
        "correctness_status": out.correctness_status,
        "feedback": out.feedback,
        "correct_explanation": out.correct_explanation,
        "missing_concepts": out.missing_concepts,
        "error_category": out.error_category,
        "suggested_next_action": out.suggested_next_action,
        "evaluation_method": out.evaluation_method,
    }


# ─── Adaptive Recovery Attempts (Hard Cap: 3) ─────────

@router.post("/learning/recovery")
async def submit_recovery_attempt(
    payload: SubmitRecoveryAttemptRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rec_session = (
        await session.execute(
            select(RecoverySession).where(
                RecoverySession.id == payload.session_id,
                RecoverySession.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if rec_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery session not found.")

    attempt = (
        await session.execute(
            select(RecoveryAttempt).where(
                RecoveryAttempt.id == payload.attempt_id,
                RecoveryAttempt.session_id == rec_session.id,
            )
        )
    ).scalar_one_or_none()
    if attempt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery attempt not found.")

    ev = await AnswerEvaluator().evaluate(
        question=attempt.recovery_question,
        question_type="short_text",
        student_answer=payload.student_answer,
        expected_answer=attempt.expected_answer,
        max_score=1.0,
        language=payload.language,
    )
    attempt.student_answer = payload.student_answer
    attempt.score = ev.score
    attempt.correctness_status = ev.correctness_status
    attempt.feedback = ev.feedback

    state_svc = LearningStateService(session)
    await state_svc.record_event(
        user_id=current_user.id,
        concept_id=rec_session.concept_id,
        concept_label=rec_session.concept_label,
        source_type="recovery",
        score=ev.score,
        max_score=1.0,
        correctness_status=ev.correctness_status,
        metadata={"session_id": str(rec_session.id), "strategy": attempt.strategy},
    )

    next_attempt_payload = None
    if ev.correctness_status == "correct":
        rec_session.status = "resolved"
        rec_session.summary = f"Concept '{rec_session.concept_label}' understood via {attempt.strategy.replace('_', ' ')}."
        # Mark matching misconception records resolved
        misc_rows = (
            await session.execute(
                select(MisconceptionRecord).where(
                    MisconceptionRecord.user_id == current_user.id,
                    MisconceptionRecord.concept_label == rec_session.concept_label,
                    MisconceptionRecord.resolved.is_(False),
                )
            )
        ).scalars().all()
        for m in misc_rows:
            m.resolved = True
    elif rec_session.attempts_count >= rec_session.max_attempts:
        rec_session.status = "needs_revision"
        rec_session.prerequisite_recommendation = (
            f"Review foundational prerequisites for '{rec_session.concept_label}' before retrying."
        )
        rec_session.summary = (
            f"Reached {rec_session.max_attempts} supportive recovery attempts on '{rec_session.concept_label}'. "
            "Marked for revision so you can revisit calmly later."
        )
        await LearningEventRepository(session).record(
            current_user.id,
            "recovery_needs_revision",
            {
                "session_id": str(rec_session.id),
                "concept": rec_session.concept_label,
                "strategies_used": rec_session.strategies_used_json,
            },
        )
    else:
        used = list(rec_session.strategies_used_json or [])
        nxt = await RecoveryEngine().build_recovery(
            concept_label=rec_session.concept_label,
            original_question=attempt.recovery_question,
            expected_answer=attempt.expected_answer,
            student_answer=payload.student_answer,
            misconception_desc=ev.feedback,
            strategies_used=used,
            language=payload.language,
        )
        used.append(nxt.strategy)
        rec_session.attempts_count += 1
        rec_session.strategies_used_json = used
        next_row = RecoveryAttempt(
            session_id=rec_session.id,
            attempt_number=rec_session.attempts_count,
            strategy=nxt.strategy,
            alternative_explanation=nxt.alternative_explanation,
            recovery_question=nxt.recovery_question,
            expected_answer=nxt.expected_answer,
        )
        session.add(next_row)
        await session.flush()
        next_attempt_payload = {
            "session_id": str(rec_session.id),
            "attempt_id": str(next_row.id),
            "attempt_number": next_row.attempt_number,
            "max_attempts": rec_session.max_attempts,
            "strategy": next_row.strategy,
            "alternative_explanation": next_row.alternative_explanation,
            "recovery_question": next_row.recovery_question,
            "status": rec_session.status,
        }

    await session.flush()
    return {
        "session_id": str(rec_session.id),
        "status": rec_session.status,
        "attempts_count": rec_session.attempts_count,
        "max_attempts": rec_session.max_attempts,
        "evaluation": {
            "score": ev.score,
            "correctness_status": ev.correctness_status,
            "feedback": ev.feedback,
        },
        "summary": rec_session.summary,
        "prerequisite_recommendation": rec_session.prerequisite_recommendation,
        "next_recovery": next_attempt_payload,
    }


@router.get("/learning/mastery")
async def get_topic_mastery(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await LearningStateService(session).get_mastery_summary(current_user.id)


# ─── Student Progress & Misconceptions ────────────────

@router.get("/student/progress")
async def get_student_progress(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    mastery = await LearningStateService(session).get_mastery_summary(current_user.id)
    recoveries = (
        await session.execute(
            select(RecoverySession)
            .where(RecoverySession.user_id == current_user.id)
            .order_by(RecoverySession.updated_at.desc())
            .limit(20)
        )
    ).scalars().all()
    return {
        "mastery": mastery,
        "recovery_history": [
            {
                "id": str(r.id),
                "concept_label": r.concept_label,
                "status": r.status,
                "attempts_count": r.attempts_count,
                "max_attempts": r.max_attempts,
                "strategies_used": r.strategies_used_json,
                "summary": r.summary,
                "prerequisite_recommendation": r.prerequisite_recommendation,
            }
            for r in recoveries
        ],
    }


@router.get("/student/misconceptions")
async def list_student_misconceptions(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await session.execute(
            select(MisconceptionRecord)
            .where(MisconceptionRecord.user_id == current_user.id)
            .order_by(MisconceptionRecord.created_at.desc())
            .limit(50)
        )
    ).scalars().all()
    return {
        "misconceptions": [
            {
                "id": str(m.id),
                "concept_label": m.concept_label,
                "error_category": m.error_category,
                "description": m.description,
                "confidence_score": m.confidence_score,
                "confidence_level": m.confidence_level,
                "clarifying_question": m.clarifying_question,
                "recommended_strategy": m.recommended_strategy,
                "resolved": m.resolved,
                "created_at": m.created_at.isoformat(),
            }
            for m in rows
        ]
    }
