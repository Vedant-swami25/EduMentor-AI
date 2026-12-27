# EduMentorAI — Unified Learning Intelligence (Phase 5)

## 1. Unified Learning State

Implemented by `LearningStateService` (`backend/app/ai/learning/learning_state_service.py`) over immutable `concept_performance_events`, `misconception_records`, and `recovery_sessions`, synced into `student_concept_mastery`.

**Six Explicit Mastery States:**
1. `not_started`
2. `in_progress`
3. `practicing`
4. `needs_revision`
5. `demonstrating_understanding`
6. `mastered` (`>= 3` graded attempts, `>= 85%` accuracy, `>= 2` distinct evidence sources, `0` unresolved high-confidence misconceptions)

## 2. Event History

`learning_events` (exposed at `GET /api/v1/student/learning-history`) records an append-only timeline including:
`account_created`, `user_logged_in`, `onboarding_completed`, `document_uploaded`, `document_processed`, `document_ocr_required`, `rag_retrieval_performed`, `lesson_requested`, `lesson_generated`, `lesson_completed`, `video_generated`, `question_asked`, `recovery_needs_revision`, `assessment_evaluated`, `roadmap_updated`.

## 3. Honest AI Adaptation Notice

Adaptation in EduMentorAI is driven strictly by **persistent student state, misconception evidence, recovery history, curriculum prerequisites, and historical assessments** — **LLM weights are NOT retrained**.
