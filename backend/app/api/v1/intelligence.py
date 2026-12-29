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
from app.ai.providers.base_provider import extract_json_object
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models import LearningEvent
from app.db.models.media import VideoAsset
from app.db.models.phase4 import AssessmentResult
from app.db.models.student_profile import StudentProfile
from app.db.models.teaching import TeachingDocument, TeachingLesson
from app.db.models.user import User

router = APIRouter(tags=["learning-intelligence"])


class UpdateRoadmapRequest(BaseModel):
    available_minutes_per_day: int | None = Field(default=None, ge=5, le=480)
    priority_mode: str | None = Field(default=None, max_length=64)


class GenerateStudyPlanRequest(BaseModel):
    mode: str = Field(..., pattern="^(class_subject|topic)$")
    subject: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=200)
    target_days: int | None = Field(default=None, ge=1, le=90)
    hours_per_day: float | None = Field(default=None, ge=0.5, le=12.0)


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


@router.post("/student/roadmap/generate-plan")
async def generate_study_plan(
    payload: GenerateStudyPlanRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Two-mode personalized study roadmap generator:
    - ``class_subject``: Uses saved board/class profile + real DB syllabus chapters/topics.
    - ``topic``: Analyzes topic scope, difficulty & subtopics; always respects student days & hours.
    """
    from app.db.models import Chapter, Subject, Topic

    profile = (
        await session.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    level_label = (
        "Higher Education / Independent Learner"
        if not profile or profile.education_level.value == "others"
        else profile.education_level.value.replace("class_", "Class ")
    )
    board_label = (
        profile.board.value if (profile and profile.board and profile.board.value != "OTHER") else "General"
    )
    if board_label == "STATE_BOARD":
        board_label = f"State Board ({profile.board_region})" if (profile and profile.board_region) else "State Board"

    days = max(1, min(90, int(payload.target_days or (14 if payload.mode == "class_subject" else 5))))
    hrs_per_day = max(0.5, min(12.0, float(payload.hours_per_day or 1.0)))
    daily_minutes = int(round(hrs_per_day * 60))

    syllabus_items: list[dict] = []
    if payload.mode == "class_subject":
        focus = (payload.subject or "").strip()
        if not focus:
            raise HTTPException(status_code=422, detail="Please select or enter a subject.")
        default_rec_days = 14
        default_hrs = 1.0

        # Load real syllabus chapters & topics for the student's matching enrolled subject
        from app.db.models.student_profile import StudentSubject

        subj_codes: list[str] = []
        if profile is not None:
            subj_codes = list(
                (
                    await session.execute(
                        select(StudentSubject.subject_code).where(
                            StudentSubject.student_profile_id == profile.user_id
                        )
                    )
                ).scalars().all()
            )
        stmt = select(Subject)
        if subj_codes:
            stmt = stmt.where(Subject.code.in_(subj_codes))
        matched_subject = None
        for row in (await session.execute(stmt)).scalars().all():
            if row.name.strip().lower() == focus.lower() or row.code.strip().lower() == focus.lower():
                matched_subject = row
                break
        if matched_subject is not None:
            chapters = (
                await session.execute(
                    select(Chapter)
                    .where(Chapter.subject_code == matched_subject.code)
                    .order_by(Chapter.order_idx)
                )
            ).scalars().all()
            for ch in chapters:
                topics = (
                    await session.execute(
                        select(Topic).where(Topic.chapter_id == ch.id).order_by(Topic.order_idx)
                    )
                ).scalars().all()
                syllabus_items.append(
                    {
                        "chapter": ch.name,
                        "topics": [t.name for t in topics] if topics else [ch.name],
                    }
                )
    else:
        focus = (payload.topic or "").strip()
        if not focus:
            raise HTTPException(status_code=422, detail="Please enter a topic.")
        default_rec_days = 5
        default_hrs = 1.0

    plan_data: dict | None = None
    ai = NvidiaProvider()
    if ai.is_configured:
        try:
            syllabus_block = ""
            if syllabus_items:
                lines = [
                    f"- {item['chapter']}: {', '.join(item['topics'][:8])}"
                    for item in syllabus_items[:18]
                ]
                syllabus_block = (
                    "\nVerified syllabus chapters & topics (USE THESE IN DEPENDENCY ORDER, do not invent unrelated chapters):\n"
                    + "\n".join(lines)
                    + "\n"
                )
            sys_prompt = (
                "You are an expert Indian curriculum planner. Build a clear, practical, realistic "
                "day-wise study roadmap. Respect topic prerequisites and difficulty (give harder topics "
                "more time, never split blindly equally). Include learning, practice, revision, and "
                "assessment preparation days without repeating generic tasks. Output valid JSON ONLY."
            )
            user_prompt = (
                f"Mode: {payload.mode}\nTarget: {focus}\nStudent Level: {level_label} · {board_label}\n"
                f"Student-selected days: {days} (EXACTLY {days} day objects required!)\n"
                f"Student-selected daily study time: {daily_minutes} minutes/day ({hrs_per_day} hr/day)\n"
                f"{syllabus_block}\n"
                "Return JSON with EXACTLY this shape:\n"
                "{\n"
                '  "title": "concise roadmap title",\n'
                '  "difficulty": "easy|medium|hard",\n'
                '  "recommended_days": number,\n'
                '  "recommended_hours_per_day": number,\n'
                '  "total_expected_hours": number,\n'
                '  "summary": "1 concise sentence explaining the sequence",\n'
                '  "days": [\n'
                '    {\n'
                '      "day": 1,\n'
                '      "topic": "main topic for the day",\n'
                '      "subtopics": ["subtopic 1", "subtopic 2"],\n'
                '      "goal": "specific, achievable daily learning goal",\n'
                '      "type": "learn|practice|revision|assessment",\n'
                '      "tasks": ["concise action 1", "concise action 2"],\n'
                f'      "estimated_minutes": {daily_minutes}\n'
                "    }\n"
                "  ]\n"
                "}"
            )
            resp = await ai.generate(
                prompt=user_prompt,
                system_prompt=sys_prompt,
                temperature=0.25,
                max_tokens=2600,
                json_mode=True,
                enable_thinking=False,
            )
            parsed = extract_json_object(resp.text)
            if isinstance(parsed, dict) and isinstance(parsed.get("days"), list) and parsed["days"]:
                plan_data = parsed
        except Exception:
            plan_data = None

    # Clean syllabus-grounded fallback if AI is temporarily unavailable (never fake topics)
    if plan_data is None:
        units: list[tuple[str, list[str]]] = []
        if syllabus_items:
            for item in syllabus_items:
                units.append((item["chapter"], item["topics"]))
        else:
            units.append((focus, [f"{focus} Core Concepts", f"{focus} Examples & Applications"]))

        sample_days: list[dict] = []
        learn_days = max(1, days - (2 if days >= 5 else 1 if days >= 2 else 0))
        for d in range(1, days + 1):
            if days >= 2 and d == days:
                sample_days.append(
                    {
                        "day": d,
                        "topic": f"{focus} Assessment Prep",
                        "subtopics": [u[0] for u in units[:3]],
                        "goal": f"Test your readiness on {focus} and review weak areas",
                        "type": "assessment",
                        "tasks": [
                            f"Take a timed self-check covering {focus}",
                            "Review any missed concepts and note formulas to revisit",
                        ],
                        "estimated_minutes": daily_minutes,
                    }
                )
            elif days >= 5 and d == days - 1:
                sample_days.append(
                    {
                        "day": d,
                        "topic": f"{focus} Revision",
                        "subtopics": [u[0] for u in units[:4]],
                        "goal": f"Consolidate key concepts, definitions, and solved problems for {focus}",
                        "type": "revision",
                        "tasks": [
                            "Revise summary notes and core formulas",
                            "Solve mixed practice questions without looking at solutions",
                        ],
                        "estimated_minutes": daily_minutes,
                    }
                )
            else:
                unit_idx = min(len(units) - 1, int(((d - 1) * len(units)) / max(1, learn_days)))
                u_name, u_subs = units[unit_idx]
                sample_days.append(
                    {
                        "day": d,
                        "topic": u_name,
                        "subtopics": u_subs[:4],
                        "goal": f"Understand and practice {u_name}",
                        "type": "practice" if (d > 1 and d % 3 == 0) else "learn",
                        "tasks": [
                            f"Study {u_name} step by step in Teaching Room",
                            f"Practice problems from {u_subs[0]}" if u_subs else f"Practice key questions on {u_name}",
                        ],
                        "estimated_minutes": daily_minutes,
                    }
                )

        rec_d = max(len(units) + 2, 4) if syllabus_items else default_rec_days
        plan_data = {
            "title": f"{focus} — {days}-Day Study Roadmap",
            "difficulty": "medium",
            "recommended_days": rec_d,
            "recommended_hours_per_day": default_hrs,
            "total_expected_hours": round(rec_d * default_hrs, 1),
            "summary": f"Focused {days}-day plan for {level_label} ({board_label}) at {daily_minutes} min/day.",
            "days": sample_days,
        }

    # Strictly normalize output length & daily minutes to respect student's chosen duration
    raw_days = [d for d in (plan_data.get("days") or []) if isinstance(d, dict)]
    normalized_days: list[dict] = []
    for idx, d in enumerate(raw_days[:days], start=1):
        subs = [str(s).strip() for s in (d.get("subtopics") or []) if str(s).strip()][:5]
        tasks = [str(t).strip() for t in (d.get("tasks") or []) if str(t).strip()][:4]
        dtype = str(d.get("type") or "learn").strip().lower()
        if dtype not in {"learn", "practice", "revision", "assessment"}:
            dtype = "learn"
        normalized_days.append(
            {
                "day": idx,
                "topic": str(d.get("topic") or focus).strip(),
                "subtopics": subs,
                "goal": str(d.get("goal") or f"Complete Day {idx} study goal").strip(),
                "type": dtype,
                "tasks": tasks or [f"Study {focus} and complete practice checks"],
                "estimated_minutes": daily_minutes,
            }
        )

    # Pad cleanly if model returned fewer days than requested
    while len(normalized_days) < days:
        next_day = len(normalized_days) + 1
        is_last = next_day == days
        normalized_days.append(
            {
                "day": next_day,
                "topic": f"{focus} {'Assessment Prep' if is_last else 'Practice & Revision'}",
                "subtopics": [],
                "goal": (
                    f"Complete a full review and practice test on {focus}"
                    if is_last
                    else f"Reinforce previous topics with targeted practice on {focus}"
                ),
                "type": "assessment" if is_last else "revision",
                "tasks": [
                    "Review notes and resolve weak areas",
                    "Solve mixed questions within the daily time limit",
                ],
                "estimated_minutes": daily_minutes,
            }
        )

    rec_days = int(plan_data.get("recommended_days") or default_rec_days)
    rec_hrs = float(plan_data.get("recommended_hours_per_day") or default_hrs)
    return {
        "mode": payload.mode,
        "target": focus,
        "level_label": level_label,
        "board_label": board_label,
        "title": str(plan_data.get("title") or f"{focus} — {days}-Day Study Roadmap"),
        "difficulty": str(plan_data.get("difficulty") or "medium"),
        "recommended_days": rec_days,
        "recommended_hours_per_day": rec_hrs,
        "total_expected_hours": float(plan_data.get("total_expected_hours") or round(rec_days * rec_hrs, 1)),
        "selected_days": days,
        "selected_hours_per_day": hrs_per_day,
        "summary": str(plan_data.get("summary") or ""),
        "days": normalized_days,
    }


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
    videos_count = int(
        (
            await session.execute(
                select(func.count(VideoAsset.id)).where(VideoAsset.user_id == uid)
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
        "videos_count": videos_count,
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
