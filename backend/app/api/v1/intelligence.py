"""Phase 5 authenticated Concept Graph, Learning State, History, Roadmap & Subject Progress APIs."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.intelligence.concept_graph import ConceptGraphService
from app.ai.intelligence.roadmap_engine import RoadmapEngine
from app.ai.learning.learning_state_service import LearningStateService
from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models import LearningEvent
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
