"""Adaptive Priority Engine & 4-Scenario Intelligent Time Management."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TimePlan:
    scenario: str  # very_limited | limited | sufficient | abundant
    needs_priority_choice: bool
    available_minutes: int
    estimated_needed_minutes: int
    guidance: str
    suggested_options: tuple[str, ...] = ()


def classify_time_scenario(
    available_minutes: int, estimated_needed_minutes: int
) -> TimePlan:
    """Classify the student's time honestly — never promises unrealistic mastery."""
    needed = max(10, estimated_needed_minutes)
    avail = max(5, available_minutes)
    ratio = avail / float(needed)

    if ratio < 0.50:
        return TimePlan(
            scenario="very_limited",
            needs_priority_choice=False,
            available_minutes=avail,
            estimated_needed_minutes=needed,
            guidance=(
                f"Time is very tight ({avail} min available vs ~{needed} min needed for full coverage). "
                "Focusing on essential prerequisites, formulas, and key definitions; lower-priority items are postponed honestly."
            ),
            suggested_options=("high_priority", "revision"),
        )
    if ratio < 0.90:
        return TimePlan(
            scenario="limited",
            needs_priority_choice=True,
            available_minutes=avail,
            estimated_needed_minutes=needed,
            guidance=(
                f"You have {avail} min available, slightly below the ~{needed} min estimated for the full plan. "
                "Choose a priority: exam prep, revision, high-priority concepts, or splitting across sessions."
            ),
            suggested_options=("exam_prep", "revision", "high_priority", "multi_session"),
        )
    if ratio < 1.50:
        return TimePlan(
            scenario="sufficient",
            needs_priority_choice=False,
            available_minutes=avail,
            estimated_needed_minutes=needed,
            guidance=(
                f"You have sufficient time ({avail} min vs ~{needed} min estimated) to cover "
                "concepts, examples, and checkpoints thoroughly."
            ),
        )
    return TimePlan(
        scenario="abundant",
        needs_priority_choice=False,
        available_minutes=avail,
        estimated_needed_minutes=needed,
        guidance=(
            f"You have extra time ({avail} min vs ~{needed} min estimated). "
            "Use it for deeper examples, application problems, conceptual checks, and spaced revision — no filler."
        ),
    )


def compute_concept_priority(
    *,
    concept_name: str,
    learning_status: str,
    is_weak_subject: bool,
    is_strong_subject: bool,
    dependents_count: int,
    unresolved_prereqs: list[str],
    open_misconceptions: int,
    recent_incorrect: int = 0,
    available_mode: str | None = None,
) -> tuple[float, str, str]:
    """Return ``(priority_score, category, transparent_reason)``."""
    score = 20.0
    reasons: list[str] = []

    if learning_status == "mastered":
        return 5.0, "mastered", f"'{concept_name}' is mastered with verified multi-signal evidence."

    if learning_status == "needs_revision":
        score += 55.0
        reasons.append("needs revision based on recent performance or unresolved gaps")
        cat = "needs_revision"
    elif open_misconceptions > 0:
        score += 45.0
        reasons.append(f"has {open_misconceptions} open misconception(s)")
        cat = "weak"
    elif unresolved_prereqs:
        score -= 10.0
        reasons.append(f"prerequisite(s) pending: {', '.join(unresolved_prereqs[:2])}")
        cat = "upcoming"
    elif learning_status in {"in_progress", "practicing", "demonstrating_understanding"}:
        score += 35.0
        reasons.append(f"currently {learning_status.replace('_', ' ')}")
        cat = "current"
    else:
        score += 20.0
        cat = "upcoming"

    if dependents_count > 0:
        boost = min(25.0, dependents_count * 12.0)
        score += boost
        reasons.append(f"unlocks {dependents_count} dependent concept(s)")
        if cat not in {"needs_revision", "weak"} and not unresolved_prereqs:
            cat = "prerequisite"

    if is_weak_subject:
        score += 20.0
        reasons.append("belongs to a focus/weak subject from your profile")
    elif is_strong_subject:
        score -= 5.0

    if recent_incorrect > 0:
        score += min(18.0, recent_incorrect * 6.0)
        reasons.append(f"{recent_incorrect} recent incorrect attempt(s)")

    if available_mode == "revision" and learning_status in {"needs_revision", "practicing"}:
        score += 15.0
    elif available_mode == "exam_prep" and dependents_count > 0:
        score += 10.0

    explanation = (
        f"'{concept_name}' is prioritized because it " + "; ".join(reasons) + "."
        if reasons
        else f"'{concept_name}' is next in your curriculum sequence."
    )
    return round(max(0.0, score), 2), cat, explanation
