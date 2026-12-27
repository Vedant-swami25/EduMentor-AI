"""Probabilistic Misconception Detection Engine.

Important guarantees:
- Treats diagnoses as **probabilistic hypotheses**, never absolute labels.
- Uses calibrated confidence levels: ``high`` (>= 0.78), ``medium`` (0.48–0.77), ``low`` (< 0.48).
- Whenever confidence is ``low``, generates a gentle clarifying question instead of a definitive diagnosis.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.learning.answer_evaluator import EvaluationOutput

_NUM_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")

CATEGORY_TO_STRATEGY: dict[str, str] = {
    "conceptual_misunderstanding": "real_world_analogy",
    "incorrect_formula_application": "step_by_step",
    "calculation_error": "worked_example",
    "missing_prerequisite": "prerequisite_revision",
    "question_misinterpretation": "simpler_explanation",
    "incorrect_reasoning": "guided_problem_solving",
    "terminology_confusion": "visual_explanation",
    "incomplete_understanding": "step_by_step",
    "guessing_or_uncertain": "simpler_explanation",
}


@dataclass
class MisconceptionDiagnosis:
    error_category: str
    description: str
    confidence_score: float
    confidence_level: str  # high | medium | low
    evidence: str
    clarifying_question: str | None
    recommended_strategy: str


def _confidence_level(score: float) -> str:
    if score >= 0.78:
        return "high"
    if score >= 0.48:
        return "medium"
    return "low"


class MisconceptionDetector:
    """Identifies likely misconceptions probabilistically from answer patterns & evaluation."""

    def analyze(
        self,
        *,
        question: str,
        question_type: str,
        concept_label: str,
        student_answer: str,
        expected_answer: str,
        evaluation: EvaluationOutput,
    ) -> MisconceptionDiagnosis | None:
        if evaluation.correctness_status == "correct":
            return None

        ans = (student_answer or "").strip()
        exp = (expected_answer or "").strip()
        q_low = (question or "").lower()

        # Specific high-confidence pattern: percentage value confused with result ("20% of 200" -> "20")
        pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", q_low)
        if pct_match and question_type in {"numerical", "short_text"}:
            pct_val = float(pct_match.group(1))
            s_num = _NUM_RE.search(ans)
            if s_num and abs(float(s_num.group(0)) - pct_val) < 1e-6:
                conf = 0.86
                return MisconceptionDiagnosis(
                    error_category="conceptual_misunderstanding",
                    description=(
                        f"Likely confusing the percentage rate ({pct_val}%) with the final calculated "
                        f"quantity rather than computing {pct_val}/100 × {pct_match.group(2)}."
                    ),
                    confidence_score=conf,
                    confidence_level=_confidence_level(conf),
                    evidence=f"Student answered '{ans}' matching the percentage rate in '{question}'.",
                    clarifying_question=None,
                    recommended_strategy="real_world_analogy",
                )

        # Sign error / factor-of-10 numeric pattern
        if question_type == "numerical":
            s_num = _NUM_RE.search(ans)
            e_num = _NUM_RE.search(exp)
            if s_num and e_num:
                sv, ev = float(s_num.group(0)), float(e_num.group(0))
                if abs(sv + ev) < 1e-4 and sv != 0:
                    conf = 0.84
                    return MisconceptionDiagnosis(
                        error_category="calculation_error",
                        description="Right numerical magnitude, but the sign (+/−) appears flipped.",
                        confidence_score=conf,
                        confidence_level=_confidence_level(conf),
                        evidence=f"Answered {sv} instead of {ev} (opposite sign).",
                        clarifying_question=None,
                        recommended_strategy="worked_example",
                    )
                if ev != 0 and (abs(sv / ev - 10.0) < 0.05 or abs(sv / ev - 0.1) < 0.005):
                    conf = 0.72
                    return MisconceptionDiagnosis(
                        error_category="calculation_error",
                        description="Possible decimal-place or power-of-10 slip during calculation.",
                        confidence_score=conf,
                        confidence_level=_confidence_level(conf),
                        evidence=f"Answered {sv} vs expected {ev} (factor of 10 difference).",
                        clarifying_question=None,
                        recommended_strategy="step_by_step",
                    )

        # Map evaluation error category to calibrated confidence
        category = evaluation.error_category or (
            "guessing_or_uncertain"
            if evaluation.correctness_status == "unclear"
            else "incomplete_understanding"
            if evaluation.correctness_status == "partial"
            else "conceptual_misunderstanding"
        )
        if category not in CATEGORY_TO_STRATEGY:
            category = "conceptual_misunderstanding"

        if category == "guessing_or_uncertain":
            conf = 0.35
        elif category == "incomplete_understanding":
            conf = 0.62
        elif category in {"incorrect_formula_application", "terminology_confusion"}:
            conf = 0.68
        else:
            # Generic wrong answer without a specific pattern => intentionally low confidence!
            conf = 0.42

        level = _confidence_level(conf)
        clarifying = (
            f"Before I assume the exact gap in '{concept_label}', could you share which step or "
            "word in the question felt most confusing?"
            if level == "low"
            else None
        )
        desc_map = {
            "guessing_or_uncertain": f"Uncertain or blank response on '{concept_label}'; not yet diagnosed as a weakness.",
            "incomplete_understanding": f"Partial grasp of '{concept_label}'; some key ideas are still missing.",
            "incorrect_formula_application": f"Formula structure or variable placement for '{concept_label}' may need reinforcement.",
            "terminology_confusion": f"Key terminology in '{concept_label}' may be mixed up.",
            "calculation_error": f"Arithmetic/calculation step error on '{concept_label}'.",
            "missing_prerequisite": f"May be missing a foundational prerequisite for '{concept_label}'.",
            "question_misinterpretation": "Answer format suggests the question wording may have been misread.",
            "incorrect_reasoning": f"Logical reasoning chain on '{concept_label}' diverged midway.",
            "conceptual_misunderstanding": f"Possible conceptual gap in '{concept_label}' — needs a clarifying check.",
        }

        return MisconceptionDiagnosis(
            error_category=category,
            description=desc_map[category],
            confidence_score=conf,
            confidence_level=level,
            evidence=f"Answer '{ans[:120]}' evaluated as '{evaluation.correctness_status}' against '{exp[:120]}'.",
            clarifying_question=clarifying,
            recommended_strategy=CATEGORY_TO_STRATEGY[category],
        )
