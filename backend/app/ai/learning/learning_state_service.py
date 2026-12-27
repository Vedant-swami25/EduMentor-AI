"""Multi-signal Learning State & Mastery Service.

Strict anti-false-mastery policy:
- Never marks a concept ``mastered`` after watching one video or answering one easy question.
- Distinguishes 6 explicit states:
  ``not_started`` | ``in_progress`` | ``practicing`` | ``needs_revision`` |
  ``demonstrating_understanding`` | ``mastered``.
- Preserves immutable history in ``concept_performance_events`` and syncs
  Phase 1 ``student_concept_mastery`` when a curriculum ``concept_id`` is attached.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import StudentConceptMastery
from app.db.models.phase4 import (
    ConceptPerformanceEvent,
    MisconceptionRecord,
    RecoverySession,
)


def compute_mastery_status(
    *,
    graded_events: int,
    accuracy_pct: float,
    distinct_sources: int,
    open_high_misconceptions: int,
    failed_recoveries: int,
    has_lesson_signal: bool,
) -> tuple[str, str]:
    """Return ``(status, transparent_reason)`` with zero arbitrary magic scores."""
    if graded_events == 0 and not has_lesson_signal:
        return "not_started", "No learning activity or graded evidence recorded yet."

    if failed_recoveries > 0:
        return (
            "needs_revision",
            f"Completed {failed_recoveries} recovery session(s) without resolving the gap; revision recommended.",
        )

    if open_high_misconceptions > 0:
        return (
            "needs_revision",
            f"{open_high_misconceptions} high-confidence misconception(s) remain unresolved.",
        )

    if graded_events == 0 and has_lesson_signal:
        return "in_progress", "Lesson started/completed, awaiting graded checkpoint or assessment evidence."

    if graded_events >= 2 and accuracy_pct < 50.0:
        return (
            "needs_revision",
            f"Accuracy is {accuracy_pct:.0f}% across {graded_events} graded attempts (below 50%).",
        )

    if (
        graded_events >= 3
        and accuracy_pct >= 85.0
        and distinct_sources >= 2
        and open_high_misconceptions == 0
    ):
        return (
            "mastered",
            f"Verified mastery: {accuracy_pct:.0f}% across {graded_events} graded attempts from {distinct_sources} distinct evidence sources with no unresolved high-confidence misconceptions.",
        )

    if graded_events >= 2 and accuracy_pct >= 75.0:
        return (
            "demonstrating_understanding",
            f"Strong progress: {accuracy_pct:.0f}% across {graded_events} graded attempts. Needs >=3 attempts from >=2 sources at >=85% for Mastered.",
        )

    return (
        "practicing",
        f"{accuracy_pct:.0f}% across {graded_events} graded attempt(s); continue practicing to build mastery evidence.",
    )


class LearningStateService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record_event(
        self,
        *,
        user_id: UUID,
        concept_label: str,
        source_type: str,
        score: float,
        max_score: float,
        correctness_status: str,
        concept_id: UUID | None = None,
        subject_code: str | None = None,
        difficulty: str = "medium",
        duration_sec: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> ConceptPerformanceEvent:
        ev = ConceptPerformanceEvent(
            user_id=user_id,
            concept_id=concept_id,
            concept_label=concept_label[:200],
            subject_code=subject_code,
            source_type=source_type,
            score=score,
            max_score=max_score,
            correctness_status=correctness_status,
            difficulty=difficulty,
            duration_sec=duration_sec,
            metadata_json=metadata or {},
        )
        self.session.add(ev)
        await self.session.flush()

        # Sync Phase 1 student_concept_mastery when linked to a curriculum Concept UUID
        if concept_id is not None and max_score > 0:
            summary = await self.get_mastery_summary(user_id)
            match = next(
                (c for c in summary["concepts"] if c["concept_label"] == concept_label),
                None,
            )
            pct = int(round(match["accuracy_pct"])) if match else int(round((score / max_score) * 100))
            row = (
                await self.session.execute(
                    select(StudentConceptMastery).where(
                        StudentConceptMastery.student_profile_id == user_id,
                        StudentConceptMastery.concept_id == concept_id,
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                self.session.add(
                    StudentConceptMastery(
                        student_profile_id=user_id,
                        concept_id=concept_id,
                        mastery_level=pct,
                        last_assessed_at=datetime.now(timezone.utc),
                        assessment_count=1,
                    )
                )
            else:
                row.mastery_level = pct
                row.last_assessed_at = datetime.now(timezone.utc)
                row.assessment_count += 1
            await self.session.flush()
        return ev

    async def get_mastery_summary(self, user_id: UUID) -> dict[str, Any]:
        events = list(
            (
                await self.session.execute(
                    select(ConceptPerformanceEvent)
                    .where(ConceptPerformanceEvent.user_id == user_id)
                    .order_by(ConceptPerformanceEvent.created_at)
                )
            )
            .scalars()
            .all()
        )
        misconceptions = list(
            (
                await self.session.execute(
                    select(MisconceptionRecord).where(MisconceptionRecord.user_id == user_id)
                )
            )
            .scalars()
            .all()
        )
        recoveries = list(
            (
                await self.session.execute(
                    select(RecoverySession).where(RecoverySession.user_id == user_id)
                )
            )
            .scalars()
            .all()
        )

        by_concept: dict[str, list[ConceptPerformanceEvent]] = defaultdict(list)
        for e in events:
            by_concept[e.concept_label].append(e)

        misc_by_concept: dict[str, list[MisconceptionRecord]] = defaultdict(list)
        for m in misconceptions:
            misc_by_concept[m.concept_label].append(m)

        rec_by_concept: dict[str, list[RecoverySession]] = defaultdict(list)
        for r in recoveries:
            rec_by_concept[r.concept_label].append(r)

        all_labels = sorted(
            set(by_concept.keys()) | set(misc_by_concept.keys()) | set(rec_by_concept.keys())
        )
        concepts_out: list[dict[str, Any]] = []
        status_counts: dict[str, int] = defaultdict(int)
        revision_recs: list[str] = []

        for label in all_labels:
            evs = by_concept.get(label, [])
            graded = [e for e in evs if e.source_type != "lesson_completed" and e.max_score > 0]
            has_lesson = any(e.source_type == "lesson_completed" for e in evs)
            total_s = sum(e.score for e in graded)
            total_m = sum(e.max_score for e in graded)
            acc = round((total_s / total_m) * 100.0, 1) if total_m > 0 else 0.0
            distinct_sources = len({e.source_type for e in graded})

            open_high = sum(
                1
                for m in misc_by_concept.get(label, [])
                if not m.resolved and m.confidence_level == "high"
            )
            failed_rec = sum(
                1 for r in rec_by_concept.get(label, []) if r.status == "needs_revision"
            )

            status, reason = compute_mastery_status(
                graded_events=len(graded),
                accuracy_pct=acc,
                distinct_sources=distinct_sources,
                open_high_misconceptions=open_high,
                failed_recoveries=failed_rec,
                has_lesson_signal=has_lesson,
            )
            status_counts[status] += 1
            if status == "needs_revision":
                revision_recs.append(f"Revise '{label}': {reason}")

            concepts_out.append(
                {
                    "concept_label": label,
                    "subject_code": evs[-1].subject_code if evs else None,
                    "status": status,
                    "reason": reason,
                    "accuracy_pct": acc,
                    "graded_attempts": len(graded),
                    "distinct_sources": distinct_sources,
                    "open_misconceptions": sum(
                        1 for m in misc_by_concept.get(label, []) if not m.resolved
                    ),
                    "recovery_sessions": len(rec_by_concept.get(label, [])),
                }
            )

        return {
            "concepts": concepts_out,
            "summary_counts": dict(status_counts),
            "total_events": len(events),
            "total_misconceptions": len(misconceptions),
            "total_recovery_sessions": len(recoveries),
            "revision_recommendations": revision_recs,
            "note": "Adaptation is driven by persistent learning evidence — model weights are NOT retrained.",
        }
