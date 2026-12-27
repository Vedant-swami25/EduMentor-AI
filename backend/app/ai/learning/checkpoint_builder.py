"""Builds meaningful conceptual checkpoints from a lesson & segments
(never forces every segment to contain a question).
"""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.media import LessonSegment
from app.db.models.phase4 import LearningCheckpoint
from app.db.models.teaching import TeachingLesson


async def generate_lesson_checkpoints(
    session: AsyncSession,
    lesson: TeachingLesson,
) -> list[LearningCheckpoint]:
    """Idempotently attach knowledge checkpoints at meaningful conceptual boundaries."""
    existing = list(
        (
            await session.execute(
                select(LearningCheckpoint)
                .where(
                    LearningCheckpoint.lesson_id == lesson.id,
                    LearningCheckpoint.user_id == lesson.user_id,
                )
                .order_by(LearningCheckpoint.order_idx)
            )
        )
        .scalars()
        .all()
    )
    if existing:
        return existing

    segments = list(
        (
            await session.execute(
                select(LessonSegment)
                .where(LessonSegment.lesson_id == lesson.id)
                .order_by(LessonSegment.order_idx)
            )
        )
        .scalars()
        .all()
    )

    # Calculate approximate cumulative timestamps matching Phase 3 video parts
    seg_by_title: dict[str, tuple[LessonSegment, float]] = {}
    offset = 0.0
    for seg in segments:
        seg_end = offset + float(seg.duration_estimate_sec or 15.0)
        seg_by_title[seg.title.lower()] = (seg, round(seg_end, 1))
        offset = seg_end

    lesson_json = lesson.lesson_json or {}
    kcq_list = list(lesson_json.get("knowledge_check_questions") or [])
    concepts = list(lesson_json.get("main_concepts") or [])
    rows: list[LearningCheckpoint] = []

    for idx, kcq in enumerate(kcq_list):
        q_text = str(kcq.get("question") or "").strip()
        if not q_text:
            continue
        options = [str(o) for o in (kcq.get("options") or [])]
        hint = str(kcq.get("answer_hint") or "").strip()
        concept_label = (
            str(concepts[idx % len(concepts)].get("title")) if concepts else lesson.topic
        )
        expected = options[0] if options and not hint else (hint or (options[0] if options else lesson.topic))
        q_type = "mcq" if options else "short_text"

        # Anchor checkpoint at matching concept segment end (if segments exist)
        matched_seg = seg_by_title.get(concept_label.lower())
        if matched_seg is None and segments:
            seg_idx = min(len(segments) - 1, idx + 1)
            matched_seg = (segments[seg_idx], round((seg_idx + 1) * 15.0, 1))

        row = LearningCheckpoint(
            lesson_id=lesson.id,
            segment_id=matched_seg[0].id if matched_seg else None,
            user_id=lesson.user_id,
            order_idx=idx,
            timestamp_sec=matched_seg[1] if matched_seg else None,
            concept_label=concept_label[:200],
            question=q_text,
            question_type=q_type,
            options_json=options,
            expected_answer=expected,
            evaluation_criteria="Conceptual correctness and clarity.",
            difficulty="easy" if lesson.mode == "basic_overview" else "hard" if lesson.mode == "topic_mastery" else "medium",
            max_marks=2.0 if q_type == "short_text" else 1.0,
            required=True,
        )
        session.add(row)
        rows.append(row)

    # Guarantee at least one meaningful checkpoint if lesson lacked knowledge_check_questions
    if not rows:
        concept_label = str(concepts[0].get("title")) if concepts else lesson.topic
        summary_list = list(lesson_json.get("summary") or [])
        expected = str(summary_list[0]) if summary_list else lesson.topic
        row = LearningCheckpoint(
            lesson_id=lesson.id,
            segment_id=segments[-1].id if segments else None,
            user_id=lesson.user_id,
            order_idx=0,
            timestamp_sec=round(offset, 1) if segments else None,
            concept_label=concept_label[:200],
            question=f"In your own words, explain the core idea of {concept_label}.",
            question_type="conceptual_reasoning",
            options_json=[],
            expected_answer=expected,
            evaluation_criteria="Demonstrates understanding of the main concept.",
            difficulty="medium",
            max_marks=2.0,
            required=True,
        )
        session.add(row)
        rows.append(row)

    await session.flush()
    return rows


async def get_lesson_checkpoint_completion(
    session: AsyncSession, user_id: UUID, lesson_id: UUID
) -> tuple[int, int]:
    """Return ``(attempted_required_count, total_required_count)``."""
    from app.db.models.phase4 import StudentResponse

    cps = list(
        (
            await session.execute(
                select(LearningCheckpoint).where(
                    LearningCheckpoint.lesson_id == lesson_id,
                    LearningCheckpoint.user_id == user_id,
                    LearningCheckpoint.required.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    if not cps:
        return 0, 0
    cp_ids = [c.id for c in cps]
    attempted = set(
        (
            await session.execute(
                select(StudentResponse.checkpoint_id).where(
                    StudentResponse.user_id == user_id,
                    StudentResponse.checkpoint_id.in_(cp_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    return len(attempted), len(cps)
