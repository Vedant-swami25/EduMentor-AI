# EduMentorAI — Personalized Roadmap & Priority Engine (Phase 5)

**Modules:**
- `backend/app/ai/intelligence/priority_engine.py`
- `backend/app/ai/intelligence/roadmap_engine.py`

## 1. Adaptive Priority Scoring

`compute_concept_priority()` combines:
- Learning status (`needs_revision` boosted highest; `mastered` lowest)
- Open misconception count
- Prerequisite importance (`dependents_count` unlocks downstream concepts)
- Unresolved prerequisite blockers (prevents recommending advanced nodes prematurely)
- Onboarding strong/weak subject signals
- Recent incorrect attempts
- Selected time-priority mode (`exam_prep`, `revision`, `high_priority`, `multi_session`)

Every item carries a human-readable `reason` explaining why it was prioritized.

## 2. Four-Scenario Intelligent Time Management

| Ratio (`available / needed`) | Scenario | Behavior |
|---|---|---|
| `< 0.50` | `very_limited` | Prioritizes essential prerequisites/formulas; marks remaining items `postponed=true`; never falsely promises full mastery |
| `0.50–0.89` | `limited` | Prompts student to choose priority (`exam_prep`, `revision`, `high_priority`, `multi_session`) |
| `0.90–1.49` | `sufficient` | Covers full concept, examples, and checkpoints without nagging about exams |
| `>= 1.50` | `abundant` | Recommends deeper examples, application problems, and spaced revision (no filler) |

## 3. Roadmap Categories

`completed`, `current`, `upcoming`, `prerequisite`, `weak`, `needs_revision`, `recommended`, `mastered`.

## 4. API Endpoints

- `GET /api/v1/student/roadmap`
- `POST /api/v1/student/roadmap/refresh`
- `GET /api/v1/student/roadmap/recommendations`
- `GET /api/v1/student/roadmap/next`
- `GET /api/v1/student/progress/subjects`
