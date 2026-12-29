"""Automatic concise topic-based teaching video script generator.

Turns a student's topic (plus auto-loaded class/board/subject/language) into a
validated, concise, visual-ready teaching script sized adaptively:
- simple concept: ~2–3 minutes (~260–400 words)
- normal topic: ~3–5 minutes (~400–620 words)
- complex topic: ~5–8 minutes (~620–960 words)
- overly broad topic: teaches the core concept & suggests smaller lessons

Uses the locked primary reasoning provider (NVIDIA Nemotron 3.5 Super VL 120B)
with ``enable_thinking=False`` and strict Pydantic validation (one retry on
malformed JSON, zero infinite loops, zero fabricated fallback lessons).
"""
from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.ai.video.script_builder import (
    LayoutType,
    SegmentSpec,
    TeachingScript,
    VisualType,
    estimate_speech_duration_sec,
    partition_into_parts,
)
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("auto_script_generator")

ComplexityLevel = Literal["simple", "normal", "complex"]
SupportedVideoLang = Literal["en", "hi", "hinglish", "mr"]

_ALLOWED_VISUALS = frozenset(
    {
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
    }
)
_ALLOWED_LAYOUTS = frozenset(
    {"teacher_focused", "teacher_and_diagram", "full_visual", "formula_focused", "summary_layout"}
)
_ALLOWED_EXPRESSIONS = frozenset(
    {"neutral", "happy", "encouraging", "thinking", "explaining", "emphasizing"}
)
_ALLOWED_GESTURES = frozenset(
    {"idle", "explaining", "pointing", "welcoming", "summarizing"}
)

_BOARD_DISPLAY = {
    "CBSE": "CBSE",
    "ICSE": "ICSE",
    "STATE_BOARD": "State Board",
    "OTHER": "General",
}

_LANGUAGE_INSTRUCTIONS = {
    "en": "Write narration, titles, and slide bullets in clear, conversational English.",
    "hi": (
        "Write narration, titles, and slide bullets in natural conversational Hindi using "
        "Devanagari script. Keep universal math/science symbols and formulas readable (e.g., F = m × a)."
    ),
    "hinglish": (
        "Write narration, titles, and slide bullets in natural conversational Hinglish using "
        "dual script so pronunciation stays native: write all Hindi words in Devanagari script and "
        "keep standard English academic/technical terms in English script (e.g., "
        "'अब हम समझते हैं कि photosynthesis का process कैसे काम करता है।' or "
        "'Force mass और acceleration के product के बराबर होता है।'). "
        "Do NOT write Hindi words in Roman/English letters."
    ),
    "mr": (
        "Write narration, titles, and slide bullets in natural conversational Marathi using "
        "Devanagari script. Keep universal math/science formulas readable."
    ),
}


class AutoScriptGenerationError(Exception):
    """Student-safe error raised when automatic video script creation fails."""

    def __init__(self, message: str, error_code: str = "SCRIPT_GENERATION_FAILED") -> None:
        super().__init__(message)
        self.error_code = error_code


class AutoScriptCheckpoint(BaseModel):
    question: str = Field(min_length=6, max_length=320)
    options: list[str] = Field(min_length=2, max_length=4)
    correct_answer: str = Field(min_length=1, max_length=200)
    explanation: str = Field(min_length=6, max_length=420)
    concept_label: str = Field(default="Key Concept", max_length=160)

    @field_validator("options", mode="before")
    @classmethod
    def _clean_options(cls, v: Any) -> list[str]:
        if not isinstance(v, list):
            return []
        return [str(x).strip()[:160] for x in v if str(x).strip()][:4]


class AutoScriptSegment(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    narration: str = Field(min_length=20, max_length=1400)
    visual_type: VisualType = "bullet_board"
    layout_type: LayoutType = "teacher_and_diagram"
    avatar_expression: str = "explaining"
    avatar_gesture: str = "explaining"
    visual_points: list[str] = Field(default_factory=list, max_length=6)
    formula: str | None = Field(default=None, max_length=120)
    graph_curve: Literal["linear", "quadratic", "sine"] | None = None
    graph_label: str | None = Field(default=None, max_length=60)
    subtitle: str | None = Field(default=None, max_length=220)
    checkpoint: AutoScriptCheckpoint | None = None

    @field_validator("visual_type", mode="before")
    @classmethod
    def _coerce_visual(cls, v: Any) -> str:
        s = str(v or "bullet_board").strip().lower()
        return s if s in _ALLOWED_VISUALS else "bullet_board"

    @field_validator("layout_type", mode="before")
    @classmethod
    def _coerce_layout(cls, v: Any) -> str:
        s = str(v or "teacher_and_diagram").strip().lower()
        return s if s in _ALLOWED_LAYOUTS else "teacher_and_diagram"

    @field_validator("avatar_expression", mode="before")
    @classmethod
    def _coerce_expr(cls, v: Any) -> str:
        s = str(v or "explaining").strip().lower()
        return s if s in _ALLOWED_EXPRESSIONS else "explaining"

    @field_validator("avatar_gesture", mode="before")
    @classmethod
    def _coerce_gesture(cls, v: Any) -> str:
        s = str(v or "explaining").strip().lower()
        return s if s in _ALLOWED_GESTURES else "explaining"

    @field_validator("visual_points", mode="before")
    @classmethod
    def _coerce_points(cls, v: Any) -> list[str]:
        if not isinstance(v, list):
            return []
        return [str(x).strip()[:160] for x in v if str(x).strip()][:6]


class AutoVideoScript(BaseModel):
    lesson_title: str = Field(min_length=2, max_length=180)
    summary_line: str = Field(default="", max_length=320)
    complexity: ComplexityLevel = "normal"
    is_broad_topic: bool = False
    broad_topic_note: str | None = Field(default=None, max_length=300)
    suggested_subtopics: list[str] = Field(default_factory=list, max_length=5)
    learning_objectives: list[str] = Field(default_factory=list, max_length=5)
    key_formulas: list[str] = Field(default_factory=list, max_length=6)
    examples: list[str] = Field(default_factory=list, max_length=5)
    summary_points: list[str] = Field(default_factory=list, max_length=6)
    next_topic: str = Field(default="", max_length=180)
    segments: list[AutoScriptSegment] = Field(min_length=4, max_length=8)


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", txt, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        return txt[start : end + 1]
    return txt


def _age_level_guidance(class_level: int | None) -> str:
    if class_level is None:
        return (
            "Adapt tone and depth clearly to a school student: clear sentences, relatable examples, "
            "and explain any technical word before using it."
        )
    if class_level <= 5:
        return (
            f"STRICT CLASS {class_level} (PRIMARY SCHOOL) STYLE: Use very simple words and short, "
            "friendly sentences. Use familiar everyday examples (toys, fruits, coins, dice, playground, home). "
            "Explain any new or difficult word right away in simple language. Avoid technical jargon, "
            "advanced formulas, or abstract notation unless gently introduced with an everyday analogy."
        )
    if class_level <= 8:
        return (
            f"CLASS {class_level} (MIDDLE SCHOOL) STYLE: Use clear, encouraging explanations with "
            "relatable real-life examples, step-by-step reasoning, and simple visual analogies. "
            "Introduce standard terms gently and explain what each means."
        )
    if class_level <= 10:
        return (
            f"CLASS {class_level} (HIGH SCHOOL) STYLE: Provide balanced, structured explanations "
            "using accurate scientific and mathematical terminology, clear formulas where relevant, "
            "worked examples, and practical real-world applications."
        )
    return (
        f"CLASS {class_level} (SENIOR SECONDARY) STYLE: Provide detailed, conceptually rigorous "
        "explanations using precise subject-specific terminology, key equations/principles, "
        "logical derivations, and real-world or exam-relevant applications."
    )


def _build_prompts(
    *,
    topic: str,
    class_level: int | None,
    board: str | None,
    subject: str | None,
    language: str,
) -> tuple[str, str]:
    board_label = _BOARD_DISPLAY.get((board or "").upper().strip(), board or "CBSE")
    class_label = f"Class {class_level}" if class_level else "School / College"
    subject_label = (subject or "").strip() or "Auto-detect from topic"
    lang_key = (language or "en").lower().strip()
    lang_rule = _LANGUAGE_INSTRUCTIONS.get(lang_key, _LANGUAGE_INSTRUCTIONS["en"])
    age_rule = _age_level_guidance(class_level)

    system_prompt = (
        "You are an expert, warm Indian school teacher creating a concise, visually rich "
        "educational video lesson script.\n"
        "You MUST respond ONLY with a valid JSON object matching the requested schema — no markdown, "
        "no commentary outside JSON.\n\n"
        "RULES:\n"
        "1. Keep the video concise and focused — NEVER cover an entire chapter or textbook.\n"
        "2. Adaptive length by topic complexity:\n"
        "   - 'simple' concept (e.g., Photosynthetic leaf part, basic definition): 5 segments, ~260–390 total narration words (~2–3 min).\n"
        "   - 'normal' topic (e.g., Newton's Second Law, Quadratic Formula, Causes of 1857 Revolt): 6 segments, ~400–620 total narration words (~3–5 min).\n"
        "   - 'complex' topic (e.g., Electromagnetic Induction, DNA Replication, Organic Mechanisms): 6–7 segments, ~620–920 total narration words (~5–7 min).\n"
        "3. If the topic is TOO BROAD (e.g., 'Physics', 'World History', 'Class 10 Science', 'Algebra'), "
        "set is_broad_topic=true, focus the script on ONE core foundational idea, set broad_topic_note, "
        "and provide 3–4 concise suggested_subtopics for follow-up lessons.\n"
        "4. Required teaching arc across segments:\n"
        "   - Segment 1: Short welcoming introduction (visual_type='title_slide', avatar_gesture='welcoming')\n"
        "   - Middle segments: Core concept explanation, key points, one clear real-world example, "
        "and a helpful visual/diagram/formula/graph explanation.\n"
        "   - Final segment: Short crisp recap (visual_type='summary_board', layout_type='summary_layout', avatar_gesture='summarizing').\n"
        "5. Choose RICH visual teaching diagrams that ACTUALLY illustrate the topic (vary layouts across segments!):\n"
        "   - Use 'probability_visual' for probability, chance, coins, dice, marbles, or likelihood scale.\n"
        "   - Use 'photosynthesis_diagram' for plant/leaf photosynthesis concepts (sunlight, CO2, water, O2).\n"
        "   - Use 'geometry_diagram' for shapes, triangles, circles, angles, perimeter, or area.\n"
        "   - Use 'physics_diagram' for force, motion, acceleration, gravity, or Newton's laws.\n"
        "   - Use 'timeline_diagram' for history events, dates, or chronological sequences.\n"
        "   - Use 'comparison_card' to contrast two ideas side by side (e.g., Certain vs Impossible).\n"
        "   - Use 'formula_card' (with 'formula' field and layout_type='formula_focused') for equations/laws/math.\n"
        "   - Use 'graph_plot' (with graph_curve='linear'|'quadratic'|'sine' and graph_label) ONLY when a graph clarifies the concept.\n"
        "   - Use 'concept_diagram' (layout_type='full_visual', 3–5 concise step strings in visual_points) for processes, cycles, or derivations.\n"
        "   - Use 'bullet_board' only when no richer diagram applies.\n"
        "6. Keep visual_points short (<= 14 words each, 2–5 items per slide) so diagrams stay clean and readable.\n"
        "7. Be factually accurate, clear, age-appropriate, and avoid filler or repetition.\n"
        "8. COMPREHENSION CHECKPOINTS: Attach 2–3 natural multiple-choice checkpoints (3–4 for complex lessons) "
        "ONLY on segments AFTER explaining an important concept, definition, formula, or example. "
        "NEVER place a checkpoint on Segment 1 (the introduction). Each checkpoint MUST test ONLY what the teacher "
        "just explained in that segment or earlier segments. Provide 3–4 short distinct options, set correct_answer "
        "EXACTLY equal to one of the options, and write a simple, warm 1–2 sentence explanation for the student. "
        "Match question difficulty strictly to the student's class level.\n"
        f"9. AGE LEVEL: {age_rule}\n"
        f"10. LANGUAGE: {lang_rule}"
    )

    user_prompt = (
        f"Topic: {topic}\n"
        f"Student level: {class_label}\n"
        f"Education board: {board_label}\n"
        f"Subject: {subject_label}\n"
        f"Language: {lang_key}\n\n"
        "Return JSON with exactly this shape:\n"
        "{\n"
        '  "lesson_title": "concise title",\n'
        '  "summary_line": "one sentence summary",\n'
        '  "complexity": "simple" | "normal" | "complex",\n'
        '  "is_broad_topic": false,\n'
        '  "broad_topic_note": null,\n'
        '  "suggested_subtopics": ["..."],\n'
        '  "learning_objectives": ["...", "..."],\n'
        '  "key_formulas": ["..."],\n'
        '  "examples": ["..."],\n'
        '  "summary_points": ["...", "..."],\n'
        '  "next_topic": "...",\n'
        '  "segments": [\n'
        "    {\n"
        '      "title": "short slide title",\n'
        '      "narration": "conversational spoken explanation for this segment",\n'
        '      "visual_type": "title_slide|probability_visual|photosynthesis_diagram|geometry_diagram|physics_diagram|timeline_diagram|comparison_card|bullet_board|concept_diagram|formula_card|graph_plot|summary_board",\n'
        '      "layout_type": "teacher_focused|teacher_and_diagram|full_visual|formula_focused|summary_layout",\n'
        '      "avatar_expression": "happy|encouraging|explaining|emphasizing|thinking|neutral",\n'
        '      "avatar_gesture": "welcoming|explaining|pointing|summarizing|idle",\n'
        '      "visual_points": ["concise bullet or step"],\n'
        '      "formula": "optional equation",\n'
        '      "graph_curve": "linear|quadratic|sine or null",\n'
        '      "graph_label": "optional label",\n'
        '      "subtitle": "optional title slide subtitle",\n'
        '      "checkpoint": null OR {\n'
        '        "concept_label": "short concept name",\n'
        '        "question": "short MCQ testing what was just taught",\n'
        '        "options": ["Option A", "Option B", "Option C"],\n'
        '        "correct_answer": "Option A",\n'
        '        "explanation": "simple encouraging explanation of the right answer"\n'
        "      }\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    return system_prompt, user_prompt


def auto_script_to_lesson_json(script: AutoVideoScript) -> dict[str, Any]:
    """Convert an ``AutoVideoScript`` into a Phase 2–compatible ``lesson_json`` dict."""
    intro_text = script.segments[0].narration if script.segments else script.summary_line
    main_concepts = [
        {"title": seg.title, "explanation": seg.narration}
        for seg in script.segments[1:-1]
    ]
    step_items = [
        {"step_number": idx, "heading": seg.title, "detail": "; ".join(seg.visual_points[:3]) or seg.narration[:140]}
        for idx, seg in enumerate(script.segments[1:-1], start=1)
    ]
    summary_list = script.summary_points or (
        script.segments[-1].visual_points if script.segments else []
    )
    return {
        "lesson_title": script.lesson_title,
        "learning_objectives": script.learning_objectives or [f"Understand {script.lesson_title}"],
        "prerequisite_knowledge": [],
        "introduction": intro_text,
        "simple_explanation": script.summary_line or intro_text,
        "detailed_explanation": "\n\n".join(s.narration for s in script.segments[1:-1]),
        "definitions": [],
        "formulas": script.key_formulas,
        "main_concepts": main_concepts,
        "step_by_step_explanations": step_items,
        "examples": script.examples,
        "real_world_applications": [],
        "common_mistakes": [],
        "important_points": summary_list,
        "knowledge_check_questions": [],
        "summary": summary_list,
        "suggested_next_topic": script.next_topic,
        "auto_video_meta": {
            "complexity": script.complexity,
            "is_broad_topic": script.is_broad_topic,
            "broad_topic_note": script.broad_topic_note,
            "suggested_subtopics": script.suggested_subtopics,
        },
    }


def auto_script_to_teaching_script(
    script: AutoVideoScript,
    language: str,
    max_part_seconds: int | None = None,
) -> TeachingScript:
    """Convert validated ``AutoVideoScript`` into segment specs ready for Mithi TTS + FFmpeg."""
    seg_specs: list[SegmentSpec] = []
    for idx, seg in enumerate(script.segments):
        clean_nar = " ".join(seg.narration.split()).strip()
        payload: dict[str, Any] = {"items": seg.visual_points}
        if seg.visual_type == "title_slide":
            payload["subtitle"] = seg.subtitle or script.summary_line
            if not payload["items"]:
                payload["items"] = script.learning_objectives[:3]
        elif seg.visual_type == "formula_card":
            payload["formula"] = seg.formula or (seg.visual_points[0] if seg.visual_points else seg.title)
        elif seg.visual_type == "concept_diagram":
            payload["steps"] = seg.visual_points
        elif seg.visual_type == "graph_plot":
            payload["curve"] = seg.graph_curve or "quadratic"
            payload["label"] = seg.graph_label or seg.title
        elif seg.visual_type == "summary_board":
            if not payload["items"]:
                payload["items"] = script.summary_points[:5]
            payload["next_topic"] = script.next_topic

        # Ensure narration doesn't wildly blow past max budget on a single segment
        seg_specs.append(
            SegmentSpec(
                order_idx=idx,
                title=seg.title[:300],
                narration_text=clean_nar,
                caption_text=clean_nar,
                visual_type=seg.visual_type,
                visual_description=f"{seg.visual_type} visual for {seg.title}",
                visual_payload=payload,
                layout_type=seg.layout_type,
                avatar_expression=seg.avatar_expression,
                avatar_gesture=seg.avatar_gesture,
                duration_estimate_sec=estimate_speech_duration_sec(clean_nar),
                source_refs=[],
            )
        )

    partitioned, total_parts = partition_into_parts(
        seg_specs, max_part_seconds=max_part_seconds or settings.VIDEO_MAX_SEGMENT_SECONDS
    )
    total_sec = round(sum(s.duration_estimate_sec for s in partitioned), 1)
    return TeachingScript(
        lesson_title=script.lesson_title,
        language=language,
        total_estimated_sec=total_sec,
        total_parts=total_parts,
        segments=partitioned,
    )


async def generate_auto_video_script(
    *,
    topic: str,
    class_level: int | None = None,
    board: str | None = None,
    subject: str | None = None,
    language: str = "en",
    provider: NvidiaProvider | None = None,
) -> AutoVideoScript:
    """Generate and validate a concise topic video script (single retry on JSON error)."""
    clean_topic = " ".join((topic or "").split()).strip()
    if len(clean_topic) < 2:
        raise AutoScriptGenerationError(
            "Please enter a topic to generate your video lesson.",
            error_code="INVALID_TOPIC",
        )

    ai = provider or NvidiaProvider()
    if not ai.is_configured:
        raise AutoScriptGenerationError(
            "Video lesson generation is temporarily unavailable right now.",
            error_code="NOT_CONFIGURED",
        )

    system_prompt, user_prompt = _build_prompts(
        topic=clean_topic,
        class_level=class_level,
        board=board,
        subject=subject,
        language=language,
    )

    last_err: str = ""
    for attempt in range(2):
        prompt = (
            user_prompt
            if attempt == 0
            else f"{user_prompt}\n\nIMPORTANT: Your previous response had invalid JSON ({last_err}). Return ONLY a strictly valid JSON object."
        )
        try:
            resp = await ai.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.35 if attempt == 0 else 0.15,
                max_tokens=2400,
                json_mode=True,
                enable_thinking=False,
            )
        except ProviderNotConfiguredError as exc:
            logger.error("auto_script_not_configured", error=str(exc))
            raise AutoScriptGenerationError(
                "Video lesson generation is temporarily unavailable right now.",
                error_code="NOT_CONFIGURED",
            ) from exc
        except ProviderError as exc:
            logger.error("auto_script_provider_error", status=exc.status_code, error=str(exc))
            if exc.status_code == 429:
                raise AutoScriptGenerationError(
                    "Too many requests right now. Please wait a moment and try again.",
                    error_code="RATE_LIMIT_EXCEEDED",
                ) from exc
            raise AutoScriptGenerationError(
                "We couldn't prepare your lesson script right now. Please try again shortly.",
                error_code="SERVICE_UNAVAILABLE",
            ) from exc
        except Exception as exc:
            logger.error("auto_script_unexpected_error", error=str(exc))
            raise AutoScriptGenerationError(
                "We couldn't prepare your lesson script right now. Please try again shortly.",
                error_code="SERVICE_UNAVAILABLE",
            ) from exc

        raw = _strip_json_fences(resp.text)
        try:
            data = json.loads(raw)
            validated = AutoVideoScript.model_validate(data)
            logger.info(
                "auto_script_generated",
                topic=clean_topic[:80],
                language=language,
                complexity=validated.complexity,
                segments=len(validated.segments),
                words=sum(len(s.narration.split()) for s in validated.segments),
                is_broad=validated.is_broad_topic,
            )
            return validated
        except (json.JSONDecodeError, ValidationError) as exc:
            last_err = str(exc)[:180]
            logger.warning("auto_script_validation_retry", attempt=attempt + 1, error=last_err)

    raise AutoScriptGenerationError(
        "We received an incomplete lesson script. Please try generating again.",
        error_code="INVALID_SCRIPT_FORMAT",
    )


async def persist_auto_video_checkpoints(
    session: Any,
    lesson: Any,
    auto_script: AutoVideoScript,
    seg_rows: list[Any],
    class_level: int | None = None,
) -> list[Any]:
    """Persist milestone comprehension checkpoints linked to their real video segments.

    Initial ``timestamp_sec`` values use estimated narration offsets and are overwritten
    with exact measured Mithi TTS durations inside ``MediaJobRunner.run_job()``.
    """
    from sqlalchemy import delete

    from app.db.models.phase4 import LearningCheckpoint

    await session.execute(
        delete(LearningCheckpoint).where(LearningCheckpoint.lesson_id == lesson.id)
    )
    await session.flush()

    difficulty = "easy" if (class_level is not None and class_level <= 5) else "medium"
    if class_level is not None and class_level >= 11:
        difficulty = "hard"

    created: list[LearningCheckpoint] = []
    est_elapsed = 0.0
    for idx, seg_spec in enumerate(auto_script.segments):
        seg_row = seg_rows[idx] if idx < len(seg_rows) else None
        est_dur = float(getattr(seg_row, "duration_estimate_sec", 15.0) or 15.0)
        est_end = est_elapsed + est_dur
        est_elapsed = est_end + 0.18

        cp = seg_spec.checkpoint
        if cp is None or idx == 0 or seg_row is None:
            continue
        if len(cp.options) < 2:
            continue

        # Normalize expected_answer to match an actual option string when possible
        expected = cp.correct_answer.strip()
        matched = next(
            (opt for opt in cp.options if opt.strip().lower() == expected.lower()),
            cp.options[0],
        )

        row = LearningCheckpoint(
            lesson_id=lesson.id,
            segment_id=seg_row.id,
            user_id=lesson.user_id,
            order_idx=len(created),
            timestamp_sec=max(2.0, round(est_end - 0.5, 1)),
            concept_label=(cp.concept_label or seg_spec.title)[:200],
            question=cp.question.strip(),
            question_type="mcq",
            options_json=cp.options,
            expected_answer=matched,
            evaluation_criteria=cp.explanation.strip(),
            difficulty=difficulty,
            max_marks=1.0,
            required=True,
        )
        session.add(row)
        created.append(row)

    if created:
        await session.flush()
    return created
