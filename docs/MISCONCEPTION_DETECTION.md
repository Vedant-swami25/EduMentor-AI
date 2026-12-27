# EduMentorAI — Misconception Detection (Phase 4)

**Module:** `backend/app/ai/learning/misconception_detector.py`

## 1. Probabilistic Design Principles

- Misconception diagnosis is **probabilistic**, never a definitive label of student weakness.
- Every record stores `confidence_score` (`0.0–1.0`) and `confidence_level`:
  - **`high`** (`>= 0.78`)
  - **`medium`** (`0.48–0.77`)
  - **`low`** (`< 0.48`)
- When confidence is **`low`**, the system attaches a gentle **`clarifying_question`** instead of assuming a definite misunderstanding.

## 2. Supported Categories & Mapped Recovery Strategies

| Error Category | Default Recovery Strategy |
|---|---|
| `conceptual_misunderstanding` | `real_world_analogy` |
| `incorrect_formula_application` | `step_by_step` |
| `calculation_error` | `worked_example` |
| `missing_prerequisite` | `prerequisite_revision` |
| `question_misinterpretation` | `simpler_explanation` |
| `incorrect_reasoning` | `guided_problem_solving` |
| `terminology_confusion` | `visual_explanation` |
| `incomplete_understanding` | `step_by_step` |
| `guessing_or_uncertain` | `simpler_explanation` |

## 3. High-Confidence Pattern Detectors

- **Percentage confusion:** e.g., `"What is 20% of 200?"` answered `"20"` → detects likely confusion between percentage rate and final quantity (`confidence_score = 0.86`, `high`).
- **Flipped sign:** right magnitude, opposite sign → `calculation_error` (`0.84`, `high`).
- **Factor-of-10 decimal slip:** → `calculation_error` (`0.72`, `medium`).

Records are stored in `misconception_records` and marked `resolved=true` once the student resolves the concept in recovery.
