"""Structured TeachingScript builder turning a Phase 2 StructuredLesson into
synchronized segments with visuals, layouts, avatar expressions/gestures,
narration scripts, and strict <= 10-minute (600s) video part partitioning.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.config import settings

VisualType = Literal[
    "title_slide",
    "bullet_board",
    "concept_diagram",
    "formula_card",
    "graph_plot",
    "summary_board",
    "probability_visual",
    "photosynthesis_diagram",
    "geometry_diagram",
    "physics_diagram",
    "timeline_diagram",
    "comparison_card",
]
LayoutType = Literal[
    "teacher_focused",
    "teacher_and_diagram",
    "full_visual",
    "formula_focused",
    "summary_layout",
]


class SegmentSpec(BaseModel):
    order_idx: int
    part_number: int = 1
    title: str
    narration_text: str
    caption_text: str
    visual_type: VisualType = "bullet_board"
    visual_description: str = ""
    visual_payload: dict[str, Any] = Field(default_factory=dict)
    layout_type: LayoutType = "teacher_and_diagram"
    avatar_expression: str = "explaining"
    avatar_gesture: str = "explaining"
    duration_estimate_sec: float = 15.0
    source_refs: list[dict[str, Any]] = Field(default_factory=list)


class TeachingScript(BaseModel):
    lesson_title: str
    language: str = "en"
    total_estimated_sec: float = 0.0
    total_parts: int = 1
    segments: list[SegmentSpec] = Field(min_length=1)


def estimate_speech_duration_sec(text: str) -> float:
    """Estimate natural teaching narration duration (~135 words/min)."""
    words = len((text or "").split())
    return round(max(4.0, (words / 135.0) * 60.0), 1)


def _detect_formula_like(text: str) -> bool:
    return any(sym in (text or "") for sym in ("=", "≈", "√", "∑", "∫", "²", "³"))


def partition_into_parts(
    segments: list[SegmentSpec], max_part_seconds: int | None = None
) -> tuple[list[SegmentSpec], int]:
    """Assign ``part_number`` so NO rendered video part exceeds 10 minutes (600s)."""
    limit = max_part_seconds or settings.VIDEO_MAX_SEGMENT_SECONDS
    part = 1
    acc = 0.0
    for seg in segments:
        if acc > 0 and acc + seg.duration_estimate_sec > limit:
            part += 1
            acc = 0.0
        seg.part_number = part
        acc += seg.duration_estimate_sec
    return segments, part


def build_script_from_lesson(
    lesson_json: dict[str, Any],
    language: str = "en",
    sources_json: list[dict[str, Any]] | None = None,
    max_part_seconds: int | None = None,
) -> TeachingScript:
    """Deterministically compile a Phase 2 ``StructuredLesson`` into a rich ``TeachingScript``
    without inventing facts or skipping explanations.
    """
    title = str(lesson_json.get("lesson_title") or "AI Teacher Lesson").strip()
    objectives = list(lesson_json.get("learning_objectives") or [])
    prereqs = list(lesson_json.get("prerequisite_knowledge") or [])
    intro = str(lesson_json.get("introduction") or "").strip()
    concepts = list(lesson_json.get("main_concepts") or [])
    steps = list(lesson_json.get("step_by_step_explanations") or [])
    examples = list(lesson_json.get("examples") or [])
    apps = list(lesson_json.get("real_world_applications") or [])
    mistakes = list(lesson_json.get("common_mistakes") or [])
    summary = list(lesson_json.get("summary") or [])
    next_topic = str(lesson_json.get("suggested_next_topic") or "").strip()
    sources = list(sources_json or [])

    segments: list[SegmentSpec] = []

    def _add(
        seg_title: str,
        narration: str,
        visual_type: VisualType,
        layout_type: LayoutType,
        visual_payload: dict[str, Any],
        expression: str = "explaining",
        gesture: str = "explaining",
        visual_desc: str = "",
        refs: list[dict[str, Any]] | None = None,
    ) -> None:
        clean_nar = " ".join((narration or "").split()).strip()
        if not clean_nar:
            return
        segments.append(
            SegmentSpec(
                order_idx=len(segments),
                title=seg_title[:300],
                narration_text=clean_nar,
                caption_text=clean_nar,
                visual_type=visual_type,
                visual_description=visual_desc or f"{visual_type} visual for {seg_title}",
                visual_payload=visual_payload,
                layout_type=layout_type,
                avatar_expression=expression,
                avatar_gesture=gesture,
                duration_estimate_sec=estimate_speech_duration_sec(clean_nar),
                source_refs=list(refs or []),
            )
        )

    # 1. Opening welcome slide
    open_nar = f"Welcome! Today we are learning {title}. {intro}".strip()
    if objectives:
        open_nar += " By the end, you will understand: " + "; ".join(str(o) for o in objectives[:3]) + "."
    _add(
        seg_title=title,
        narration=open_nar,
        visual_type="title_slide",
        layout_type="teacher_and_diagram",
        visual_payload={"subtitle": intro, "items": objectives},
        expression="happy",
        gesture="welcoming",
        visual_desc="Lesson title slide with learning objectives",
        refs=sources[:2],
    )

    # 2. Prerequisites (if any)
    if prereqs:
        _add(
            seg_title="Prerequisites",
            narration="Before we dive in, let's quickly recall what you should already know: "
            + ", ".join(str(p) for p in prereqs)
            + ".",
            visual_type="bullet_board",
            layout_type="teacher_focused",
            visual_payload={"items": prereqs},
            expression="encouraging",
            gesture="explaining",
        )

    # 3. Main concepts (switch to formula_focused automatically for equations)
    for idx, c in enumerate(concepts, start=1):
        c_title = str(c.get("title") or f"Concept {idx}")
        c_exp = str(c.get("explanation") or "").strip()
        is_formula = _detect_formula_like(c_exp) or _detect_formula_like(c_title)
        _add(
            seg_title=c_title,
            narration=f"{c_title}. {c_exp}",
            visual_type="formula_card" if is_formula else "bullet_board",
            layout_type="formula_focused" if is_formula else "teacher_and_diagram",
            visual_payload={"formula": c_exp[:48], "items": [c_exp]}
            if is_formula
            else {"items": [c_exp]},
            expression="emphasizing" if is_formula else "explaining",
            gesture="pointing",
            refs=sources[:2],
        )

    # 4. Step-by-step explanation flowchart
    if steps:
        step_labels = [
            f"{s.get('heading', '')}: {s.get('detail', '')}".strip(": ") for s in steps
        ]
        nar = "Let's walk through this step by step. " + " ".join(
            f"Step {s.get('step_number', i + 1)}, {s.get('heading', '')}: {s.get('detail', '')}"
            for i, s in enumerate(steps)
        )
        _add(
            seg_title="Step-by-Step Breakdown",
            narration=nar,
            visual_type="concept_diagram",
            layout_type="full_visual",
            visual_payload={"steps": step_labels},
            expression="explaining",
            gesture="pointing",
            visual_desc="Sequential flowchart of concept steps",
        )

    # 5. Examples & Real-world applications
    if examples or apps:
        combined = [f"Example: {e}" for e in examples] + [f"Application: {a}" for a in apps]
        nar = ""
        if examples:
            nar += "Here are clear examples: " + " ".join(str(e) for e in examples) + " "
        if apps:
            nar += "In the real world, this is used in: " + " ".join(str(a) for a in apps)
        _add(
            seg_title="Examples & Applications",
            narration=nar.strip(),
            visual_type="bullet_board",
            layout_type="teacher_and_diagram",
            visual_payload={"items": combined},
            expression="encouraging",
            gesture="explaining",
        )

    # 6. Common mistakes
    if mistakes:
        _add(
            seg_title="Common Mistakes to Avoid",
            narration="Watch out for these common mistakes: " + " ".join(str(m) for m in mistakes),
            visual_type="bullet_board",
            layout_type="teacher_focused",
            visual_payload={"items": mistakes},
            expression="thinking",
            gesture="pointing",
        )

    # 7. Summary & Next Topic
    if summary:
        sum_nar = "Let's summarize what we learned today: " + " ".join(str(s) for s in summary)
        if next_topic:
            sum_nar += f" Next, I recommend exploring {next_topic}."
        _add(
            seg_title="Lesson Summary",
            narration=sum_nar,
            visual_type="summary_board",
            layout_type="summary_layout",
            visual_payload={"items": summary, "next_topic": next_topic},
            expression="happy",
            gesture="summarizing",
        )

    partitioned, total_parts = partition_into_parts(segments, max_part_seconds=max_part_seconds)
    total_sec = round(sum(s.duration_estimate_sec for s in partitioned), 1)
    return TeachingScript(
        lesson_title=title,
        language=language,
        total_estimated_sec=total_sec,
        total_parts=total_parts,
        segments=partitioned,
    )
