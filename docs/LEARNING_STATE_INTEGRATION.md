# EduMentorAI — Learning State & Mastery Integration (Phase 4)

**Module:** `backend/app/ai/learning/learning_state_service.py`

## 1. Anti-False-Mastery Policy

A concept is **never** marked `mastered` simply because a student watched a video or answered one easy question correctly.

## 2. Six Explicit Mastery States

| State | Rule / Evidence Required |
|---|---|
| `not_started` | 0 events & no lesson signal |
| `in_progress` | Lesson started/completed, awaiting graded checkpoint/assessment evidence |
| `needs_revision` | `>= 1` failed recovery session (`needs_revision`), **OR** `>= 1` open high-confidence misconception, **OR** `< 50%` accuracy across `>= 2` graded attempts |
| `practicing` | `>= 1` graded attempt not meeting `demonstrating_understanding` or `mastered` |
| `demonstrating_understanding` | `>= 2` graded attempts with `>= 75%` accuracy (below `mastered` thresholds) |
| `mastered` | **`>= 3` graded attempts**, **`>= 85%` accuracy**, **`>= 2` distinct evidence sources** (e.g., `checkpoint` + `assessment`), and **0 unresolved high-confidence misconceptions** |

Every status returns a transparent human-readable `reason` displayed directly on the Topic Mastery page.

## 3. Persistence & Phase 1 Sync

- Immutable evidence rows append to `concept_performance_events` (source types: `lesson_completed`, `checkpoint`, `recovery`, `assessment`).
- Whenever a `concept_id` UUID is linked, `student_concept_mastery` (Phase 1 table) is updated synchronously.
- Explicit disclosure shown in UI & API: adaptation uses persistent student evidence — **model weights are NOT retrained**.
