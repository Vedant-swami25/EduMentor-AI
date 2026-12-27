"""Personalized Learning Roadmap Engine combining:
Student Profile + Curriculum Concept Graph + Unified Learning State +
Misconception History + Priority Engine + Intelligent Time Management.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.intelligence.concept_graph import ConceptGraphService
from app.ai.intelligence.priority_engine import (
    classify_time_scenario,
    compute_concept_priority,
)
from app.ai.learning.learning_state_service import LearningStateService
from app.db.models.phase5 import LearningRoadmap, RoadmapItem
from app.db.repositories.learning_events import LearningEventRepository
from app.db.repositories.student_profiles import StudentProfileRepository


class RoadmapEngine:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.graph_service = ConceptGraphService(session)
        self.state_service = LearningStateService(session)
        self.profile_repo = StudentProfileRepository(session)
        self.events = LearningEventRepository(session)

    async def build_or_update_roadmap(
        self,
        user_id: UUID,
        *,
        available_minutes_per_day: int | None = None,
        priority_mode: str | None = None,
    ) -> dict[str, Any]:
        profile = await self.profile_repo.get_by_user_id(user_id)
        enrolled_codes = (
            await self.profile_repo.get_enrolled_subjects(user_id) if profile else []
        )
        strong_set = (
            set(await self.profile_repo.get_strong_subjects(user_id)) if profile else set()
        )
        weak_set = (
            set(await self.profile_repo.get_weak_subjects(user_id)) if profile else set()
        )

        # Load existing roadmap to preserve time/priority preferences if omitted
        roadmap = (
            await self.session.execute(
                select(LearningRoadmap).where(LearningRoadmap.user_id == user_id)
            )
        ).scalar_one_or_none()
        minutes = (
            available_minutes_per_day
            if available_minutes_per_day is not None
            else (roadmap.available_minutes_per_day if roadmap else 30)
        )
        p_mode = priority_mode if priority_mode is not None else (roadmap.priority_mode if roadmap else None)

        # Load Concept Graph (scoped to student's subjects when enrolled, otherwise full sample graph)
        nodes = await self.graph_service.load_graph(enrolled_codes or None)
        if not nodes and enrolled_codes:
            nodes = await self.graph_service.load_graph(None)

        mastery = await self.state_service.get_mastery_summary(user_id)
        mastery_by_label = {c["concept_label"].lower(): c for c in mastery["concepts"]}

        # Calculate priority for every curriculum concept node
        id_to_name = {cid: n.name for cid, n in nodes.items()}
        draft_items: list[dict[str, Any]] = []
        ordered_ids = self.graph_service.topological_order(nodes)

        for cid in ordered_ids:
            node = nodes[cid]
            m = mastery_by_label.get(node.name.lower())
            status = m["status"] if m else "not_started"
            open_misc = m["open_misconceptions"] if m else 0

            unresolved_prereqs: list[str] = []
            for pid in node.prerequisites:
                p_name = id_to_name.get(pid, "")
                pm = mastery_by_label.get(p_name.lower())
                if not pm or pm["status"] in {"not_started", "needs_revision"}:
                    if p_name:
                        unresolved_prereqs.append(p_name)

            prio, cat, reason = compute_concept_priority(
                concept_name=node.name,
                learning_status=status,
                is_weak_subject=node.subject_code in weak_set,
                is_strong_subject=node.subject_code in strong_set,
                dependents_count=len(node.dependents),
                unresolved_prereqs=unresolved_prereqs,
                open_misconceptions=open_misc,
                available_mode=p_mode,
            )
            draft_items.append(
                {
                    "concept_id": node.id,
                    "concept_label": node.name,
                    "subject_code": node.subject_code,
                    "chapter_name": node.chapter_name,
                    "topic_name": node.topic_name,
                    "category": cat,
                    "learning_status": status,
                    "priority_score": prio,
                    "reason": reason,
                    "estimated_minutes": node.estimated_minutes,
                    "difficulty": node.difficulty,
                    "locked_by_prerequisites": unresolved_prereqs,
                    "postponed": False,
                }
            )

        # Also include any non-curriculum free-topic concepts from student's learning history
        known_labels = {d["concept_label"].lower() for d in draft_items}
        for c in mastery["concepts"]:
            if c["concept_label"].lower() not in known_labels:
                prio, cat, reason = compute_concept_priority(
                    concept_name=c["concept_label"],
                    learning_status=c["status"],
                    is_weak_subject=False,
                    is_strong_subject=False,
                    dependents_count=0,
                    unresolved_prereqs=[],
                    open_misconceptions=c["open_misconceptions"],
                    available_mode=p_mode,
                )
                draft_items.append(
                    {
                        "concept_id": None,
                        "concept_label": c["concept_label"],
                        "subject_code": c.get("subject_code"),
                        "chapter_name": "Custom Topics",
                        "topic_name": c["concept_label"],
                        "category": cat,
                        "learning_status": c["status"],
                        "priority_score": prio,
                        "reason": reason,
                        "estimated_minutes": 20,
                        "difficulty": "medium",
                        "locked_by_prerequisites": [],
                        "postponed": False,
                    }
                )

        # Sort highest priority first (keeping mastered at end)
        draft_items.sort(
            key=lambda x: (x["learning_status"] == "mastered", -x["priority_score"], x["concept_label"])
        )

        # Mark the single highest-priority unlocked non-mastered concept as "recommended"
        recommended_next: dict[str, Any] = {}
        for item in draft_items:
            if item["learning_status"] != "mastered" and not item["locked_by_prerequisites"]:
                if item["category"] not in {"needs_revision", "weak"}:
                    item["category"] = "recommended"
                recommended_next = {
                    "concept_label": item["concept_label"],
                    "subject_code": item["subject_code"],
                    "chapter_name": item["chapter_name"],
                    "topic_name": item["topic_name"],
                    "priority_score": item["priority_score"],
                    "reason": item["reason"],
                    "estimated_minutes": item["estimated_minutes"],
                    "action": "revise" if item["learning_status"] == "needs_revision" else "learn",
                }
                break

        # Intelligent 4-scenario Time Management
        active_needed = sum(
            d["estimated_minutes"]
            for d in draft_items
            if d["learning_status"] != "mastered"
        ) or 20
        time_plan = classify_time_scenario(minutes, min(active_needed, 120))
        if time_plan.scenario == "very_limited":
            budget = minutes
            for item in draft_items:
                if item["learning_status"] == "mastered":
                    continue
                if budget <= 0:
                    item["postponed"] = True
                else:
                    budget -= item["estimated_minutes"]

        # Persist roadmap & replace roadmap items atomically
        if roadmap is None:
            roadmap = LearningRoadmap(
                user_id=user_id,
                available_minutes_per_day=minutes,
                time_scenario=time_plan.scenario,
                priority_mode=p_mode,
                summary=time_plan.guidance,
                recommended_next_json=recommended_next,
                version=1,
            )
            self.session.add(roadmap)
            await self.session.flush()
        else:
            roadmap.available_minutes_per_day = minutes
            roadmap.time_scenario = time_plan.scenario
            roadmap.priority_mode = p_mode
            roadmap.summary = time_plan.guidance
            roadmap.recommended_next_json = recommended_next
            roadmap.version += 1
            await self.session.execute(
                delete(RoadmapItem).where(RoadmapItem.roadmap_id == roadmap.id)
            )
            await self.session.flush()

        for idx, d in enumerate(draft_items):
            self.session.add(
                RoadmapItem(
                    roadmap_id=roadmap.id,
                    user_id=user_id,
                    concept_id=d["concept_id"],
                    concept_label=d["concept_label"][:200],
                    subject_code=d["subject_code"],
                    chapter_name=d["chapter_name"],
                    topic_name=d["topic_name"],
                    category=d["category"],
                    learning_status=d["learning_status"],
                    priority_score=d["priority_score"],
                    reason=d["reason"],
                    estimated_minutes=d["estimated_minutes"],
                    difficulty=d["difficulty"],
                    locked_by_prerequisites_json=d["locked_by_prerequisites"],
                    postponed=d["postponed"],
                    order_idx=idx,
                )
            )
        await self.session.flush()

        await self.events.record(
            user_id,
            "roadmap_updated",
            {
                "version": roadmap.version,
                "time_scenario": time_plan.scenario,
                "items": len(draft_items),
                "recommended": recommended_next.get("concept_label"),
            },
        )

        # Subject-wise progress aggregation (100% real data, zero fake numbers)
        subj_stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"total": 0, "mastered": 0, "needs_revision": 0, "in_progress": 0}
        )
        for d in draft_items:
            scode = d["subject_code"] or "CUSTOM"
            subj_stats[scode]["total"] += 1
            if d["learning_status"] == "mastered":
                subj_stats[scode]["mastered"] += 1
            elif d["learning_status"] == "needs_revision":
                subj_stats[scode]["needs_revision"] += 1
            elif d["learning_status"] != "not_started":
                subj_stats[scode]["in_progress"] += 1

        return {
            "roadmap_id": str(roadmap.id),
            "version": roadmap.version,
            "available_minutes_per_day": minutes,
            "time_plan": {
                "scenario": time_plan.scenario,
                "needs_priority_choice": time_plan.needs_priority_choice,
                "available_minutes": time_plan.available_minutes,
                "estimated_needed_minutes": time_plan.estimated_needed_minutes,
                "guidance": time_plan.guidance,
                "suggested_options": list(time_plan.suggested_options),
            },
            "priority_mode": p_mode,
            "recommended_next": recommended_next,
            "subject_progress": [
                {
                    "subject_code": sc,
                    **vals,
                    "progress_pct": round((vals["mastered"] / vals["total"]) * 100.0, 1)
                    if vals["total"] > 0
                    else 0.0,
                }
                for sc, vals in subj_stats.items()
            ],
            "items": [
                {
                    "concept_id": str(d["concept_id"]) if d["concept_id"] else None,
                    "concept_label": d["concept_label"],
                    "subject_code": d["subject_code"],
                    "chapter_name": d["chapter_name"],
                    "topic_name": d["topic_name"],
                    "category": d["category"],
                    "learning_status": d["learning_status"],
                    "priority_score": d["priority_score"],
                    "reason": d["reason"],
                    "estimated_minutes": d["estimated_minutes"],
                    "difficulty": d["difficulty"],
                    "locked_by_prerequisites": d["locked_by_prerequisites"],
                    "postponed": d["postponed"],
                }
                for d in draft_items
            ],
            "summary_counts": mastery["summary_counts"],
            "note": "Recommendations reflect persistent learning evidence and curriculum prerequisites — model weights are NOT retrained.",
        }
