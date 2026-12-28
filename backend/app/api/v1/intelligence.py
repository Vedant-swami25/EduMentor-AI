"""Phase 5 authenticated Concept Graph, Learning State, History, Roadmap & Subject Progress APIs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.intelligence.concept_graph import ConceptGraphService
from app.ai.intelligence.roadmap_engine import RoadmapEngine
from app.ai.learning.learning_state_service import LearningStateService
from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models import LearningEvent
from app.db.models.phase4 import AssessmentResult
from app.db.models.teaching import TeachingDocument, TeachingLesson
from app.db.models.user import User

router = APIRouter(tags=["learning-intelligence"])


class UpdateRoadmapRequest(BaseModel):
    available_minutes_per_day: int | None = Field(default=None, ge=5, le=480)
    priority_mode: str | None = Field(default=None, max_length=64)


# ─── Concept Graph ────────────────────────────────────

@router.get("/concepts/graph")
async def get_concept_graph(
    subject_code: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    svc = ConceptGraphService(session)
    return await svc.serialize_graph([subject_code] if subject_code else None)


@router.get("/concepts/{concept_id}")
async def get_concept_detail(
    concept_id: UUID,
    _current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    detail = await ConceptGraphService(session).get_concept_detail(concept_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concept not found.")
    return detail


# ─── Unified Learning State & Event History ───────────

@router.get("/student/learning-state")
@router.get("/student/mastery")
async def get_unified_learning_state(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await LearningStateService(session).get_mastery_summary(current_user.id)


@router.get("/student/learning-history")
async def get_learning_history(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await session.execute(
            select(LearningEvent)
            .where(LearningEvent.user_id == current_user.id)
            .order_by(desc(LearningEvent.created_at))
            .limit(limit)
        )
    ).scalars().all()
    return {
        "events": [
            {
                "id": str(ev.id),
                "event_type": ev.event_type,
                "payload": ev.payload,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in rows
        ],
        "total": len(rows),
    }


# ─── Personalized Learning Roadmap ────────────────────

@router.get("/student/roadmap")
async def get_student_roadmap(
    available_minutes_per_day: int | None = Query(default=None, ge=5, le=480),
    priority_mode: str | None = Query(default=None, max_length=64),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await RoadmapEngine(session).build_or_update_roadmap(
        current_user.id,
        available_minutes_per_day=available_minutes_per_day,
        priority_mode=priority_mode,
    )


@router.post("/student/roadmap/refresh")
async def refresh_student_roadmap(
    payload: UpdateRoadmapRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await RoadmapEngine(session).build_or_update_roadmap(
        current_user.id,
        available_minutes_per_day=payload.available_minutes_per_day,
        priority_mode=payload.priority_mode,
    )


@router.get("/student/roadmap/recommendations")
async def get_roadmap_recommendations(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rm = await RoadmapEngine(session).build_or_update_roadmap(current_user.id)
    top = [i for i in rm["items"] if i["learning_status"] != "mastered"][:5]
    return {
        "recommendations": top,
        "time_plan": rm["time_plan"],
        "recommended_next": rm["recommended_next"],
    }


@router.get("/student/roadmap/next")
async def get_roadmap_next(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rm = await RoadmapEngine(session).build_or_update_roadmap(current_user.id)
    return {
        "recommended_next": rm["recommended_next"],
        "time_plan": rm["time_plan"],
    }


@router.get("/student/progress/subjects")
async def get_subject_progress(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rm = await RoadmapEngine(session).build_or_update_roadmap(current_user.id)
    return {"subjects": rm["subject_progress"]}


@router.get("/student/progress/overview")
async def get_progress_overview(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Real aggregated progress data strictly scoped to the authenticated student.
    Returns zero/empty values when no activity exists — never fabricates metrics.
    """
    uid = current_user.id
    mastery = await LearningStateService(session).get_mastery_summary(uid)
    roadmap = await RoadmapEngine(session).build_or_update_roadmap(uid)

    lessons_total = int(
        (
            await session.execute(
                select(func.count(TeachingLesson.id)).where(TeachingLesson.user_id == uid)
            )
        ).scalar_one()
        or 0
    )
    lessons_completed = int(
        (
            await session.execute(
                select(func.count(TeachingLesson.id)).where(
                    TeachingLesson.user_id == uid,
                    TeachingLesson.completed.is_(True),
                )
            )
        ).scalar_one()
        or 0
    )
    documents_count = int(
        (
            await session.execute(
                select(func.count(TeachingDocument.id)).where(TeachingDocument.user_id == uid)
            )
        ).scalar_one()
        or 0
    )

    assessment_rows = (
        await session.execute(
            select(AssessmentResult)
            .where(AssessmentResult.user_id == uid)
            .order_by(desc(AssessmentResult.evaluated_at))
            .limit(20)
        )
    ).scalars().all()
    avg_score: float | None = None
    if assessment_rows:
        avg_score = round(
            sum(float(r.percentage or 0.0) for r in assessment_rows) / len(assessment_rows),
            1,
        )

    # Weekly activity (last 7 calendar days UTC) derived strictly from real learning events
    now_utc = datetime.now(timezone.utc)
    today_date = now_utc.date()
    start_dt = datetime(
        today_date.year, today_date.month, today_date.day, tzinfo=timezone.utc
    ) - timedelta(days=6)

    recent_events = (
        await session.execute(
            select(LearningEvent)
            .where(LearningEvent.user_id == uid)
            .order_by(desc(LearningEvent.created_at))
            .limit(200)
        )
    ).scalars().all()

    day_counts: dict[str, int] = {}
    for offset in range(7):
        d = (today_date - timedelta(days=6 - offset)).isoformat()
        day_counts[d] = 0

    for ev in recent_events:
        ev_dt = ev.created_at
        if ev_dt.tzinfo is None:
            ev_dt = ev_dt.replace(tzinfo=timezone.utc)
        if ev_dt >= start_dt:
            key = ev_dt.date().isoformat()
            if key in day_counts:
                day_counts[key] += 1

    weekly_activity = [
        {"date": d, "label": datetime.fromisoformat(d).strftime("%a"), "count": c}
        for d, c in day_counts.items()
    ]

    # Current streak of consecutive active days ending today or yesterday
    active_days = {
        (ev.created_at.replace(tzinfo=timezone.utc) if ev.created_at.tzinfo is None else ev.created_at)
        .date()
        for ev in recent_events
    }
    streak = 0
    cursor = today_date if today_date in active_days else (today_date - timedelta(days=1))
    while cursor in active_days:
        streak += 1
        cursor = cursor - timedelta(days=1)

    subject_progress = roadmap.get("subject_progress") or []
    total_tracked = sum(int(s.get("total", 0)) for s in subject_progress)
    total_mastered = sum(int(s.get("mastered", 0)) for s in subject_progress)
    overall_pct = round((total_mastered / total_tracked) * 100.0, 1) if total_tracked > 0 else 0.0

    # Student-friendly recent activity list (never expose internal event details)
    history = [
        {
            "id": str(ev.id),
            "event_type": ev.event_type,
            "created_at": ev.created_at.isoformat(),
        }
        for ev in recent_events[:15]
    ]

    return {
        "overall_progress_pct": overall_pct,
        "lessons_total": lessons_total,
        "lessons_completed": lessons_completed,
        "documents_count": documents_count,
        "assessments_taken": len(assessment_rows),
        "average_assessment_score": avg_score,
        "current_streak_days": streak,
        "weekly_activity": weekly_activity,
        "subject_progress": subject_progress,
        "assessment_history": [
            {
                "id": str(r.id),
                "percentage": round(float(r.percentage or 0.0), 1),
                "total_score": r.total_score,
                "max_score": r.max_score,
                "evaluated_at": r.evaluated_at.isoformat(),
            }
            for r in assessment_rows[:10]
        ],
        "mastery": mastery,
        "recommendations": [
            {
                "concept_label": item["concept_label"],
                "subject_code": item.get("subject_code"),
                "category": item.get("category"),
                "estimated_minutes": item.get("estimated_minutes", 15),
                "reason": item.get("reason", ""),
            }
            for item in (roadmap.get("items") or [])
            if item.get("learning_status") != "mastered"
        ][:5],
        "recent_activity": history,
    }
