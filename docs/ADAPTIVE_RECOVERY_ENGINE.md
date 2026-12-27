# EduMentorAI — Adaptive Recovery Engine (Phase 4)

**Module:** `backend/app/ai/learning/recovery_engine.py`

## 1. Seven Distinct Non-Repeating Strategies

1. `simpler_explanation`
2. `real_world_analogy`
3. `step_by_step`
4. `visual_explanation`
5. `worked_example`
6. `prerequisite_revision`
7. `guided_problem_solving`

`choose_next_strategy(preferred, already_used)` strictly skips any strategy already used in the active `recovery_sessions.strategies_used_json` — guaranteeing the teacher never repeats the exact same explanation inside a session.

## 2. Three-Attempt Hard Cap

- `MAX_RECOVERY_ATTEMPTS = 3` per checkpoint/concept recovery session.
- **Success before/on Attempt 3:** `status = "resolved"`, marks matching `misconception_records` as `resolved=true`, records `source_type="recovery"` evidence.
- **Unsuccessful after Attempt 3:** stops repeating, sets `status = "needs_revision"`, stores a calm supportive `summary`, attaches `prerequisite_recommendation`, and logs a `recovery_needs_revision` event in `learning_events`.

## 3. Cost-Safe Defaults

- Recovery defaults to fast text-based explanations first (no automatic audio/video regeneration per recovery attempt).
- Routes through `ProviderRegistry.nvidia` (locked Nemotron) when live; falls back cleanly to structured strategy templates otherwise.
