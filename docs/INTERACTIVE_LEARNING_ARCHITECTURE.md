# EduMentorAI — Interactive Learning Architecture (Phase 4)

## 1. Core Adaptive Loop

```text
TEACH (Phase 2 Lesson + Phase 3 Video)
  ↓
ASK (LearningCheckpoint anchored at meaningful conceptual boundary)
  ↓
EVALUATE (AnswerEvaluator: deterministic first -> Nemotron / honest rubric fallback)
  ↓
IDENTIFY MISCONCEPTION (MisconceptionDetector: probabilistic + calibrated confidence)
  ↓
EXPLAIN DIFFERENTLY (RecoveryEngine: 7 non-repeating strategies)
  ↓
RECOVERY QUESTION (up to 3 attempts per session)
  ↓
REEVALUATE
  ↓
UPDATE LEARNING STATE (ConceptPerformanceEvent -> multi-signal mastery)
  ↓
CONTINUE OR RECOMMEND REVISION
```

## 2. Checkpoints (`checkpoint_builder.py`)

- Generated idempotently from Phase 2 `TeachingLesson.knowledge_check_questions` (or a guaranteed conceptual reasoning prompt if empty).
- Anchored to approximate cumulative segment timestamps matching Phase 3 video parts (`timestamp_sec`).
- Never forces every segment to contain a question; placed at conceptual boundaries.
- Student-facing schema (`CheckpointPublicResponse`) **never exposes `expected_answer`**.

## 3. Historical Data Integrity

- Every student answer is stored as an **append-only** `student_responses` row with incrementing `attempt_number`.
- Prior attempts are never overwritten.
- Adaptation is driven strictly by persistent student evidence, misconception records, and recovery workflows — **model weights are NOT retrained**.

## 4. API Surface

- `POST /api/v1/learning/checkpoints/{lesson_id}/generate`
- `GET /api/v1/learning/checkpoints?lesson_id={id}`
- `POST /api/v1/learning/responses`
- `POST /api/v1/learning/evaluate`
- `POST /api/v1/learning/recovery`
- `GET /api/v1/learning/mastery`
- `GET /api/v1/student/progress`
- `GET /api/v1/student/misconceptions`
