# EduMentorAI — Phase 4 Implementation Plan

## 1. Execution Sequence

1. **Database Foundation (`backend/app/db/models/phase4.py` + `008_phase4_interactive_assessment.py`)**
   - Add additive tables: `learning_checkpoints`, `student_responses`, `answer_evaluations`, `misconception_records`, `recovery_sessions`, `recovery_attempts`, `assessments`, `assessment_questions`, `assessment_submissions`, `assessment_results`, `concept_performance_events`.
   - Reuse `student_topic_progress`, `student_concept_mastery`, `misconceptions`, and `learning_events`.

2. **Phase 4 Intelligence Engines (`backend/app/ai/learning/`)**
   - `answer_evaluator.py` — Deterministic MCQ, True/False, Fill-in-Blank, Numerical (tolerance), Formula normalization, Single-word, plus Nemotron-backed semantic evaluation (with honest rubric-keyword fallback for English, Hindi & Hinglish when Nemotron unavailable). Never marks grammatically imperfect but conceptually right answers wrong.
   - `misconception_detector.py` — Categorizes error (`conceptual_misunderstanding`, `incorrect_formula_application`, `calculation_error`, `missing_prerequisite`, `question_misinterpretation`, `incorrect_reasoning`, `terminology_confusion`, `incomplete_understanding`, `guessing_or_uncertain`) with calibrated confidence (`high` / `medium` / `low` + numeric score). Asks a clarifying question when confidence is `low`.
   - `recovery_engine.py` — 7 distinct strategies (`simpler_explanation`, `real_world_analogy`, `step_by_step`, `visual_explanation`, `worked_example`, `prerequisite_revision`, `guided_problem_solving`), strictly never repeating a strategy used in the same session. Hard cap of **3 attempts**; after 3 failures marks concept `needs_revision`, saves summary, and recommends prerequisites.
   - `checkpoint_builder.py` — Generates meaningful conceptual checkpoints from a `TeachingLesson` & `LessonSegment`s without forcing every segment to have a question.
   - `question_generator.py` — Level-aware (`class_1`–`class_12` / `others`), mode-aware (`basic_overview`, `for_exam`, `topic_mastery`), difficulty-aware (`easy`, `medium`, `hard`) question generation.
   - `assessment_service.py` — Backend-enforced unlock rules (lesson completed + required checkpoints attempted), server-side scoring only (never trusts frontend marks!), idempotent submissions, rich concept breakdown & rubric preservation.
   - `learning_state_service.py` — Multi-signal mastery state (`not_started`, `in_progress`, `practicing`, `needs_revision`, `demonstrating_understanding`, `mastered`) backed by immutable `concept_performance_events` and synced to `student_concept_mastery`.

3. **Authenticated APIs (`backend/app/api/v1/learning.py` & `assessments.py`)**
   - `/api/v1/learning/checkpoints`, `/responses`, `/evaluate`, `/recovery`, `/mastery`
   - `/api/v1/assessments`, `/{id}`, `/{id}/start`, `/{id}/submit`, `/{id}/results`
   - `/api/v1/student/progress`, `/api/v1/student/misconceptions`
   - All ownership-checked, server-scored, idempotent, and hiding internal prompts & expected answers before submission.

4. **Frontend Experience**
   - `frontend/src/lib/api/learning.ts`
   - `frontend/src/components/teaching/InteractiveCheckpoints.tsx` integrated into `Teaching Room` + video pause/resume hook in `MediaTeacherPanel.tsx`.
   - Full `frontend/src/app/(dashboard)/assessment/page.tsx` (unlock badges, start, answer, submit, detailed review page).
   - Full `frontend/src/app/(dashboard)/mastery/page.tsx` (subject/chapter/topic/concept mastery table, reasons, misconceptions, recovery history, revision recommendations).
   - Remove `"Soon"` placeholder badges from `Topic Mastery` and `Assessment` in `Sidebar.tsx`.

5. **Testing, Live Neon Migration & Docs**
   - Unit + integration tests covering all checkpoint types, Hindi/Hinglish evaluation, misconception confidence, 3-attempt recovery, unlock bypass protection, score manipulation protection, duplicate submissions, multi-signal mastery, and cross-student isolation.
   - Frontend Vitest tests, `tsc --noEmit`, `eslint`, `next build`.
   - Run Alembic `008_phase4_interactive_assessment` on live Neon PostgreSQL.
   - Write all 7 Phase 4 docs.
