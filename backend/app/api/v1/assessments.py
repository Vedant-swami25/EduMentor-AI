"""Phase 4 authenticated Assessment API routes (server-scored, unlock-enforced, idempotent)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.intelligence.roadmap_engine import RoadmapEngine
from app.ai.learning.assessment_service import AssessmentLockedError, AssessmentService
from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models.phase4 import Assessment, AssessmentQuestion, AssessmentResult
from app.db.models.user import User
from app.schemas.phase4 import (
    AssessmentDetail,
    AssessmentQuestionPublic,
    AssessmentResultResponse,
    AssessmentSummary,
    CreateAssessmentRequest,
    SubmitAssessmentRequest,
)

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post("", response_model=AssessmentDetail, status_code=status.HTTP_201_CREATED)
async def create_assessment(
    payload: CreateAssessmentRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AssessmentDetail:
    try:
        payload.validate_count_step()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    svc = AssessmentService(session)
    try:
        assessment = await svc.create_assessment(
            user_id=current_user.id,
            topic=payload.topic,
            assessment_type=payload.assessment_type,
            difficulty=payload.difficulty,
            lesson_id=payload.lesson_id,
            subject_code=payload.subject_code,
            question_count=payload.question_count,
            marks_per_question=payload.marks_per_question,
            time_limit_minutes=payload.time_limit_minutes,
            language=payload.language,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    qs = (
        await session.execute(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.assessment_id == assessment.id)
            .order_by(AssessmentQuestion.order_idx)
        )
    ).scalars().all()
    detail = AssessmentDetail.model_validate(assessment)
    detail.questions = [AssessmentQuestionPublic.model_validate(q) for q in qs]
    return detail


@router.get("", response_model=list[AssessmentSummary])
async def list_assessments(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AssessmentSummary]:
    rows = (
        await session.execute(
            select(Assessment)
            .where(Assessment.user_id == current_user.id)
            .order_by(Assessment.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [AssessmentSummary.model_validate(r) for r in rows]


@router.get("/{assessment_id}", response_model=AssessmentDetail)
async def get_assessment(
    assessment_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AssessmentDetail:
    row = (
        await session.execute(
            select(Assessment).where(
                Assessment.id == assessment_id, Assessment.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    qs = (
        await session.execute(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.assessment_id == row.id)
            .order_by(AssessmentQuestion.order_idx)
        )
    ).scalars().all()
    detail = AssessmentDetail.model_validate(row)
    detail.questions = [AssessmentQuestionPublic.model_validate(q) for q in qs]
    return detail


@router.post("/{assessment_id}/start", response_model=AssessmentDetail)
async def start_assessment(
    assessment_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AssessmentDetail:
    svc = AssessmentService(session)
    try:
        row = await svc.start_assessment(current_user.id, assessment_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AssessmentLockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    qs = (
        await session.execute(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.assessment_id == row.id)
            .order_by(AssessmentQuestion.order_idx)
        )
    ).scalars().all()
    detail = AssessmentDetail.model_validate(row)
    detail.questions = [AssessmentQuestionPublic.model_validate(q) for q in qs]
    return detail


@router.post("/{assessment_id}/submit", response_model=AssessmentResultResponse)
async def submit_assessment(
    assessment_id: UUID,
    payload: SubmitAssessmentRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AssessmentResultResponse:
    svc = AssessmentService(session)
    try:
        result, was_dup = await svc.submit_and_evaluate(
            user_id=current_user.id,
            assessment_id=assessment_id,
            answers=payload.answers,
            idempotency_key=payload.idempotency_key,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AssessmentLockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    if not was_dup:
        # Automatically refresh the student's personalized roadmap after new assessment evidence
        await RoadmapEngine(session).build_or_update_roadmap(current_user.id)

    resp = AssessmentResultResponse.model_validate(result)
    resp.was_duplicate = was_dup
    return resp


@router.get("/{assessment_id}/results", response_model=list[AssessmentResultResponse])
async def get_assessment_results(
    assessment_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AssessmentResultResponse]:
    rows = (
        await session.execute(
            select(AssessmentResult)
            .where(
                AssessmentResult.assessment_id == assessment_id,
                AssessmentResult.user_id == current_user.id,
            )
            .order_by(AssessmentResult.evaluated_at.desc())
        )
    ).scalars().all()
    return [AssessmentResultResponse.model_validate(r) for r in rows]
