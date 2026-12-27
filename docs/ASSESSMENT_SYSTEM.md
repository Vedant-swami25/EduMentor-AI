# EduMentorAI — Assessment System (Phase 4)

**Module:** `backend/app/ai/learning/assessment_service.py`  
**Routes:** `backend/app/api/v1/assessments.py`

## 1. Supported Formats & Assessment Types

- **Types:** `topic`, `chapter`, `subject`, `mixed`, `practice`, `final_topic`.
- **Question formats:** `mcq`, `true_false`, `fill_blank`, `short_text`, `explanation`, `numerical`, `formula`, `conceptual_reasoning`.
- **Duration:** `time_limit_minutes` is optional (`null` = untimed).
- **Security:** `AssessmentQuestionPublic` never exposes `expected_answer` or `rubric` before evaluation.

## 2. Server-Enforced Unlock Rules

1. Standalone practice assessments (`lesson_id = null`) are immediately unlocked.
2. Lesson-linked assessments verify live against Neon PostgreSQL on **create**, **start**, AND **submit**:
   - `lesson.completed == true`
   - All `required=true` `learning_checkpoints` for that lesson have been attempted (`>= 1` `student_responses` row).
3. Mastery/perfect scores are **NOT** required to unlock — learning completion and mastery are strictly separated.
4. Attempting `/start` or `/submit` while locked returns **`HTTP 403 Forbidden`**.

## 3. Integrity & Idempotency

- `SubmitAssessmentRequest` sets `extra="forbid"` — rejecting any client-supplied `score` / `total_score` / `marks` payload with **`HTTP 422`**.
- Duplicate submissions matching `(assessment_id, user_id, idempotency_key)` return the original `AssessmentResult` with `was_duplicate=true`.
- Every student gets isolated access (`404` on cross-student reads/starts/submissions).

## 4. Detailed Results

Each `AssessmentResult` stores:
- `total_score`, `max_score`, `percentage`, `correct_count`, `partial_count`, `incorrect_count`
- `concept_breakdown_json` (per-concept score, max, %)
- `strong_concepts_json` (`>= 75%`) & `weak_concepts_json` (`< 60%`)
- `recommendations_json`
- `question_reviews_json` (original answer, expected answer, marks awarded, feedback, explanation, rubric, missing concepts)
