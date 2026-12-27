"""Phase 4 unit tests: Answer evaluation (all formats + EN/HI/Hinglish),
probabilistic misconception detection, 3-attempt non-repeating recovery engine,
and multi-signal anti-false-mastery calculation.

Uses ZERO live/paid AI calls.
"""
from __future__ import annotations

import pytest

from app.ai.learning.answer_evaluator import AnswerEvaluator
from app.ai.learning.learning_state_service import compute_mastery_status
from app.ai.learning.misconception_detector import MisconceptionDetector
from app.ai.learning.recovery_engine import MAX_RECOVERY_ATTEMPTS, RecoveryEngine


@pytest.mark.asyncio
async def test_answer_evaluator_all_question_types_and_languages():
    ev = AnswerEvaluator()

    # MCQ
    mcq_ok = await ev.evaluate(
        question="What organelle performs photosynthesis?",
        question_type="mcq",
        student_answer="Chloroplast",
        expected_answer="Chloroplast",
        use_llm=False,
    )
    assert mcq_ok.correctness_status == "correct"
    assert mcq_ok.score == 1.0

    # Numerical within tolerance + sign error partial credit
    num_ok = await ev.evaluate(
        question="Value of g in m/s^2?",
        question_type="numerical",
        student_answer="9.81",
        expected_answer="9.8",
        tolerance=0.02,
        use_llm=False,
    )
    assert num_ok.correctness_status == "correct"

    num_sign = await ev.evaluate(
        question="Calculate acceleration:",
        question_type="numerical",
        student_answer="-5",
        expected_answer="5",
        max_score=2.0,
        use_llm=False,
    )
    assert num_sign.correctness_status == "partial"
    assert num_sign.score == 1.0

    # Formula equivalence (commutative / whitespace / multiplication symbol)
    f_ok = await ev.evaluate(
        question="State Newton's Second Law:",
        question_type="formula",
        student_answer="a*m = F",
        expected_answer="F = m * a",
        use_llm=False,
    )
    assert f_ok.correctness_status == "correct"

    # Hindi semantic fallback
    hi_ok = await ev.evaluate(
        question="प्रकाश संश्लेषण क्या है?",
        question_type="short_text",
        student_answer="पौधे सूर्य प्रकाश क्लोरोफिल से भोजन बनाते हैं",
        expected_answer="पौधे सूर्य प्रकाश क्लोरोफिल भोजन",
        language="hi",
        use_llm=False,
    )
    assert hi_ok.correctness_status == "correct"
    assert hi_ok.evaluation_method == "deterministic_fallback"

    # Hinglish partial credit
    hg_part = await ev.evaluate(
        question="Explain photosynthesis",
        question_type="explanation",
        student_answer="Plants sunlight use karke glucose banate hai",
        expected_answer="Plants use sunlight chlorophyll carbon dioxide water produce glucose oxygen",
        language="hinglish",
        use_llm=False,
    )
    assert hg_part.correctness_status == "partial"
    assert "chlorophyll" in hg_part.missing_concepts

    # Uncertain response
    unc = await ev.evaluate(
        question="Explain gravity",
        question_type="short_text",
        student_answer="I don't know",
        expected_answer="Force of attraction",
        use_llm=False,
    )
    assert unc.correctness_status == "unclear"
    assert unc.error_category == "guessing_or_uncertain"


@pytest.mark.asyncio
async def test_misconception_detector_confidence_and_percentage_pattern():
    ev = AnswerEvaluator()
    det = MisconceptionDetector()

    # Exact percentage misconception example ("20% of 200" -> "20")
    out = await ev.evaluate(
        question="What is 20% of 200?",
        question_type="numerical",
        student_answer="20",
        expected_answer="40",
        use_llm=False,
    )
    diag = det.analyze(
        question="What is 20% of 200?",
        question_type="numerical",
        concept_label="Percentage",
        student_answer="20",
        expected_answer="40",
        evaluation=out,
    )
    assert diag is not None
    assert diag.confidence_level == "high"
    assert "percentage rate" in diag.description.lower()

    # Low-confidence uncertain response asks clarifying question
    unc = await ev.evaluate(
        question="Explain momentum",
        question_type="short_text",
        student_answer="pata nahi",
        expected_answer="mass times velocity",
        use_llm=False,
    )
    diag_low = det.analyze(
        question="Explain momentum",
        question_type="short_text",
        concept_label="Momentum",
        student_answer="pata nahi",
        expected_answer="mass times velocity",
        evaluation=unc,
    )
    assert diag_low is not None
    assert diag_low.confidence_level == "low"
    assert diag_low.clarifying_question is not None


@pytest.mark.asyncio
async def test_recovery_engine_never_repeats_strategy():
    eng = RecoveryEngine()
    assert MAX_RECOVERY_ATTEMPTS == 3
    used: list[str] = []
    for _ in range(3):
        c = await eng.build_recovery(
            concept_label="Percentage",
            original_question="What is 20% of 200?",
            expected_answer="40",
            student_answer="20",
            misconception_desc="Confused rate with result",
            strategies_used=used,
            preferred_strategy="real_world_analogy",
            use_llm=False,
        )
        assert c.strategy not in used
        used.append(c.strategy)
    assert len(set(used)) == 3


def test_mastery_anti_false_mastery_rules():
    # Single easy correct answer is NOT mastered!
    st1, _ = compute_mastery_status(
        graded_events=1,
        accuracy_pct=100.0,
        distinct_sources=1,
        open_high_misconceptions=0,
        failed_recoveries=0,
        has_lesson_signal=True,
    )
    assert st1 == "practicing"

    # 3 attempts from 1 source is demonstrating_understanding, NOT mastered
    st2, _ = compute_mastery_status(
        graded_events=3,
        accuracy_pct=95.0,
        distinct_sources=1,
        open_high_misconceptions=0,
        failed_recoveries=0,
        has_lesson_signal=True,
    )
    assert st2 == "demonstrating_understanding"

    # Open high-confidence misconception forces needs_revision
    st3, _ = compute_mastery_status(
        graded_events=4,
        accuracy_pct=90.0,
        distinct_sources=2,
        open_high_misconceptions=1,
        failed_recoveries=0,
        has_lesson_signal=True,
    )
    assert st3 == "needs_revision"

    # Multi-signal strong performance with zero open high misconceptions => mastered!
    st4, reason = compute_mastery_status(
        graded_events=4,
        accuracy_pct=92.0,
        distinct_sources=2,
        open_high_misconceptions=0,
        failed_recoveries=0,
        has_lesson_signal=True,
    )
    assert st4 == "mastered"
    assert "92%" in reason
