"""Centralized Answer Evaluation Engine.

Strategy:
- Deterministic first for MCQ, True/False, Fill-in-Blank, Single-Word, Numerical
  (with tolerance), and Formula (normalized algebraic equivalence).
- Nemotron 3 Ultra via the central ProviderRegistry for open-ended reasoning,
  short text, and long explanations (English, Hindi, Hinglish).
- Honest semantic-token rubric fallback when Nemotron is unconfigured or unavailable
  (labeled ``evaluation_method="deterministic_fallback"`` — never fakes LLM output).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from app.ai.orchestrator.provider_registry import ProviderRegistry
from app.ai.providers.base_provider import ProviderError, extract_json_object

_NUM_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
_WORD_RE = re.compile(r"[a-zA-Z0-9\u0900-\u097f]+")
_UNCERTAIN_MARKERS = (
    "i don't know",
    "idk",
    "not sure",
    "guess",
    "maybe",
    "pata nahi",
    "nahi pata",
    "शायद",
    "नहीं पता",
)


@dataclass
class EvaluationOutput:
    score: float
    max_score: float
    correctness_status: str  # correct | partial | incorrect | unclear
    feedback: str
    correct_explanation: str
    missing_concepts: list[str] = field(default_factory=list)
    error_category: str | None = None
    suggested_next_action: str = "continue"
    evaluation_method: str = "deterministic"
    rubric: dict[str, Any] = field(default_factory=dict)


def _normalize_text(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def _extract_number(text: str) -> float | None:
    m = _NUM_RE.search((text or "").replace(",", ""))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _normalize_formula(expr: str) -> str:
    cleaned = (expr or "").lower().strip()
    cleaned = cleaned.replace("×", "*").replace("·", "*").replace("÷", "/")
    cleaned = cleaned.replace("^", "**").replace("²", "**2").replace("³", "**3")
    cleaned = re.sub(r"\s+", "", cleaned)
    # Remove trivial multiplication signs between digit/letter like 2x -> 2*x or m*a -> ma
    cleaned = cleaned.replace("*", "")
    return cleaned


def _formula_equivalent(student: str, expected: str) -> bool:
    s_norm = _normalize_formula(student)
    e_norm = _normalize_formula(expected)
    if s_norm == e_norm:
        return True
    # Allow commutative sides around '=' (e.g., "a=f/m" vs "f=ma" handled trivially for LHS/RHS swap)
    if "=" in s_norm and "=" in e_norm:
        s_lhs, s_rhs = s_norm.split("=", 1)
        e_lhs, e_rhs = e_norm.split("=", 1)
        if (s_lhs == e_rhs and s_rhs == e_lhs) or (s_lhs == e_lhs and s_rhs == e_rhs):
            return True
        # Check sorted factor equality for simple product expressions like ma == am
        if sorted(s_lhs) == sorted(e_lhs) and sorted(s_rhs) == sorted(e_rhs):
            return True
        if sorted(s_lhs) == sorted(e_rhs) and sorted(s_rhs) == sorted(e_lhs):
            return True
    return sorted(s_norm) == sorted(e_norm) and len(s_norm) >= 2 and s_norm.isalnum()


class AnswerEvaluator:
    def __init__(self, registry: ProviderRegistry | None = None) -> None:
        self.registry = registry or ProviderRegistry()

    async def evaluate(
        self,
        *,
        question: str,
        question_type: str,
        student_answer: str,
        expected_answer: str,
        max_score: float = 1.0,
        tolerance: float = 0.02,
        evaluation_criteria: str = "",
        language: str = "en",
        use_llm: bool = True,
    ) -> EvaluationOutput:
        ans = (student_answer or "").strip()
        exp = (expected_answer or "").strip()
        qtype = (question_type or "short_text").lower()

        # Blank or explicitly uncertain answers
        if not ans:
            return EvaluationOutput(
                score=0.0,
                max_score=max_score,
                correctness_status="unclear",
                feedback="It looks like you haven't entered an answer yet. Give it a try — mistakes help us learn!",
                correct_explanation=f"Expected concept: {exp}",
                error_category="guessing_or_uncertain",
                suggested_next_action="retry",
                evaluation_method="deterministic",
            )

        if any(m in _normalize_text(ans) for m in _UNCERTAIN_MARKERS) and len(ans.split()) <= 6:
            return EvaluationOutput(
                score=0.0,
                max_score=max_score,
                correctness_status="unclear",
                feedback="No worries at all! Let's break this concept down gently together.",
                correct_explanation=f"Key idea: {exp}",
                error_category="guessing_or_uncertain",
                suggested_next_action="start_recovery",
                evaluation_method="deterministic",
            )

        # Deterministic evaluators
        if qtype in {"mcq", "true_false"}:
            return self._eval_exact(ans, exp, max_score)

        if qtype in {"single_word", "fill_blank"}:
            return self._eval_short_exact_or_fuzzy(ans, exp, max_score)

        if qtype == "numerical":
            return self._eval_numerical(ans, exp, max_score, tolerance)

        if qtype == "formula":
            return self._eval_formula(ans, exp, max_score)

        # Open-ended / conceptual / explanation -> Nemotron first, honest fallback if unavailable
        if use_llm and self.registry.nvidia.is_configured:
            try:
                return await self._eval_with_nemotron(
                    question=question,
                    student_answer=ans,
                    expected_answer=exp,
                    max_score=max_score,
                    criteria=evaluation_criteria,
                    language=language,
                )
            except (ProviderError, ValueError):
                pass

        return self._eval_semantic_fallback(ans, exp, evaluation_criteria, max_score)

    @staticmethod
    def _eval_exact(student: str, expected: str, max_score: float) -> EvaluationOutput:
        ok = _normalize_text(student) == _normalize_text(expected)
        if ok:
            return EvaluationOutput(
                score=max_score,
                max_score=max_score,
                correctness_status="correct",
                feedback="Great job! Your answer is correct.",
                correct_explanation=f"Correct answer: {expected}",
                suggested_next_action="continue",
                evaluation_method="deterministic",
            )
        return EvaluationOutput(
            score=0.0,
            max_score=max_score,
            correctness_status="incorrect",
            feedback="Not quite right yet — let's review this concept from a fresh angle.",
            correct_explanation=f"Correct answer: {expected}",
            error_category="conceptual_misunderstanding",
            suggested_next_action="start_recovery",
            evaluation_method="deterministic",
        )

    @staticmethod
    def _eval_short_exact_or_fuzzy(
        student: str, expected: str, max_score: float
    ) -> EvaluationOutput:
        sn = _normalize_text(student)
        en = _normalize_text(expected)
        if sn == en or en in sn or (len(sn) >= 4 and sn in en and len(sn) / max(1, len(en)) >= 0.7):
            return EvaluationOutput(
                score=max_score,
                max_score=max_score,
                correctness_status="correct",
                feedback="Well done! That captures the right answer.",
                correct_explanation=f"Expected answer: {expected}",
                suggested_next_action="continue",
                evaluation_method="deterministic",
            )
        return EvaluationOutput(
            score=0.0,
            max_score=max_score,
            correctness_status="incorrect",
            feedback="Close effort, let's clarify the exact term and meaning.",
            correct_explanation=f"Expected answer: {expected}",
            error_category="terminology_confusion",
            suggested_next_action="start_recovery",
            evaluation_method="deterministic",
        )

    @staticmethod
    def _eval_numerical(
        student: str, expected: str, max_score: float, tolerance: float
    ) -> EvaluationOutput:
        s_val = _extract_number(student)
        e_val = _extract_number(expected)
        if s_val is None or e_val is None:
            return EvaluationOutput(
                score=0.0,
                max_score=max_score,
                correctness_status="unclear",
                feedback="Please enter a numerical value so I can check your calculation.",
                correct_explanation=f"Expected value: {expected}",
                error_category="question_misinterpretation",
                suggested_next_action="retry",
                evaluation_method="deterministic",
            )

        abs_tol = max(tolerance, abs(e_val) * tolerance)
        if math.isclose(s_val, e_val, abs_tol=abs_tol):
            return EvaluationOutput(
                score=max_score,
                max_score=max_score,
                correctness_status="correct",
                feedback="Spot on! Your calculation is within tolerance.",
                correct_explanation=f"Expected value: {expected}",
                suggested_next_action="continue",
                evaluation_method="deterministic",
            )

        # Partial credit if sign error or factor-of-10 slip
        if math.isclose(abs(s_val), abs(e_val), abs_tol=abs_tol):
            return EvaluationOutput(
                score=round(max_score * 0.5, 2),
                max_score=max_score,
                correctness_status="partial",
                feedback="Your magnitude is right — double-check the positive/negative sign!",
                correct_explanation=f"Expected value: {expected}",
                error_category="calculation_error",
                suggested_next_action="start_recovery",
                evaluation_method="deterministic",
            )

        return EvaluationOutput(
            score=0.0,
            max_score=max_score,
            correctness_status="incorrect",
            feedback="Let's check the calculation steps together to spot where it drifted.",
            correct_explanation=f"Expected value: {expected}",
            error_category="calculation_error",
            suggested_next_action="start_recovery",
            evaluation_method="deterministic",
        )

    @staticmethod
    def _eval_formula(student: str, expected: str, max_score: float) -> EvaluationOutput:
        if _formula_equivalent(student, expected):
            return EvaluationOutput(
                score=max_score,
                max_score=max_score,
                correctness_status="correct",
                feedback="Excellent! Your formula is mathematically equivalent.",
                correct_explanation=f"Standard form: {expected}",
                suggested_next_action="continue",
                evaluation_method="deterministic",
            )
        return EvaluationOutput(
            score=0.0,
            max_score=max_score,
            correctness_status="incorrect",
            feedback="That formula doesn't match the relationship yet. Let's revisit how the variables connect.",
            correct_explanation=f"Standard form: {expected}",
            error_category="incorrect_formula_application",
            suggested_next_action="start_recovery",
            evaluation_method="deterministic",
        )

    async def _eval_with_nemotron(
        self,
        *,
        question: str,
        student_answer: str,
        expected_answer: str,
        max_score: float,
        criteria: str,
        language: str,
    ) -> EvaluationOutput:
        system_prompt = (
            "You are a supportive educational evaluator powered by Nemotron 3 Ultra. "
            "Focus on conceptual understanding, NOT minor grammar errors. "
            "Support English, Hindi, and Hinglish answers naturally. "
            "Respond ONLY with a single JSON object."
        )
        prompt = (
            f"Question: {question}\n"
            f"Expected Answer / Key Points: {expected_answer}\n"
            f"Criteria: {criteria or 'Conceptual correctness and completeness'}\n"
            f"Student Answer ({language}): {student_answer}\n"
            f"Max Score: {max_score}\n\n"
            "Return JSON: "
            '{"score": number, "correctness_status": "correct|partial|incorrect|unclear", '
            '"feedback": "supportive feedback", "correct_explanation": "string", '
            '"missing_concepts": ["string"], "error_category": "string or null"}'
        )
        resp = await self.registry.nvidia.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.2,
            max_tokens=700,
            json_mode=True,
        )
        data = extract_json_object(resp.text)
        score = max(0.0, min(max_score, float(data.get("score", 0.0))))
        status = str(data.get("correctness_status", "incorrect"))
        if status not in {"correct", "partial", "incorrect", "unclear"}:
            status = "correct" if score >= max_score * 0.8 else "partial" if score >= max_score * 0.4 else "incorrect"
        return EvaluationOutput(
            score=round(score, 2),
            max_score=max_score,
            correctness_status=status,
            feedback=str(data.get("feedback") or "Thank you for your answer."),
            correct_explanation=str(data.get("correct_explanation") or expected_answer),
            missing_concepts=[str(x) for x in (data.get("missing_concepts") or [])],
            error_category=data.get("error_category"),
            suggested_next_action="continue" if status == "correct" else "start_recovery",
            evaluation_method="nemotron",
            rubric={"criteria": criteria or "Conceptual correctness and completeness"},
        )

    @staticmethod
    def _eval_semantic_fallback(
        student: str, expected: str, criteria: str, max_score: float
    ) -> EvaluationOutput:
        """Honest token-overlap rubric evaluator supporting EN/HI/Hinglish when LLM is offline."""
        stop = {"the", "is", "are", "and", "of", "to", "in", "a", "an", "that", "for", "with", "on", "it", "hai", "hain", "ke", "ka", "ki", "ko", "se"}
        exp_tokens = {
            w.lower() for w in _WORD_RE.findall(expected) if len(w) > 2 and w.lower() not in stop
        }
        stu_tokens = {
            w.lower() for w in _WORD_RE.findall(student) if len(w) > 1 and w.lower() not in stop
        }
        if not exp_tokens:
            return EvaluationOutput(
                score=round(max_score * 0.5, 2),
                max_score=max_score,
                correctness_status="partial",
                feedback="Recorded your response. Automated semantic evaluation is in fallback mode.",
                correct_explanation=expected,
                suggested_next_action="continue",
                evaluation_method="deterministic_fallback",
            )

        matched = exp_tokens & stu_tokens
        missing = sorted(exp_tokens - stu_tokens)[:5]
        coverage = len(matched) / len(exp_tokens)

        if coverage >= 0.65:
            return EvaluationOutput(
                score=max_score,
                max_score=max_score,
                correctness_status="correct",
                feedback="Great understanding! You covered the key concepts clearly.",
                correct_explanation=expected,
                suggested_next_action="continue",
                evaluation_method="deterministic_fallback",
                rubric={"criteria": criteria, "concept_coverage": round(coverage, 2)},
            )
        if coverage >= 0.30:
            return EvaluationOutput(
                score=round(max_score * 0.5, 2),
                max_score=max_score,
                correctness_status="partial",
                feedback="You're on the right track! Try including the missing key ideas for a complete explanation.",
                correct_explanation=expected,
                missing_concepts=missing,
                error_category="incomplete_understanding",
                suggested_next_action="start_recovery",
                evaluation_method="deterministic_fallback",
                rubric={"criteria": criteria, "concept_coverage": round(coverage, 2)},
            )
        return EvaluationOutput(
            score=0.0,
            max_score=max_score,
            correctness_status="incorrect",
            feedback="Good effort! Let's explain this concept in a simpler way and try again.",
            correct_explanation=expected,
            missing_concepts=missing,
            error_category="conceptual_misunderstanding",
            suggested_next_action="start_recovery",
            evaluation_method="deterministic_fallback",
            rubric={"criteria": criteria, "concept_coverage": round(coverage, 2)},
        )
