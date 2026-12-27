# EduMentorAI — Answer Evaluation Engine (Phase 4)

**Module:** `backend/app/ai/learning/answer_evaluator.py`

## 1. Tiered Evaluation Strategy

| Question Type | Primary Evaluator | Notes |
|---|---|---|
| `mcq`, `true_false` | Deterministic exact normalized match | Zero LLM latency/cost |
| `single_word`, `fill_blank` | Deterministic fuzzy/substring match | Tolerates minor spacing/case |
| `numerical` | Deterministic with configurable tolerance | Awards 50% partial credit for opposite-sign slip |
| `formula` | Normalized algebraic equivalence | Handles `×`, `·`, `÷`, `^`, whitespace, LHS/RHS swaps & factor order (`a*m = F` == `F = m * a`) |
| `short_text`, `explanation`, `conceptual_reasoning` | **Nemotron 3 Ultra** via existing `ProviderRegistry` | Evaluates conceptual correctness & ignores minor grammar issues; supports EN/HI/Hinglish |
| Fallback (when Nemotron unconfigured/unavailable) | Honest token-overlap rubric (`deterministic_fallback`) | Stops words filtered for EN, HI Devanagari, and Hinglish; never pretends an LLM ran |

## 2. Structured Output Contract (`EvaluationOutput`)

- `score`, `max_score`
- `correctness_status`: `correct` | `partial` | `incorrect` | `unclear`
- `feedback` (supportive & constructive)
- `correct_explanation`
- `missing_concepts`
- `error_category`
- `suggested_next_action`: `continue` | `retry` | `start_recovery`
- `evaluation_method`: `deterministic` | `nemotron` | `deterministic_fallback`
- `rubric`

Blank or explicitly uncertain responses (`"I don't know"`, `"pata nahi"`, `"नहीं पता"`) return `correctness_status="unclear"` with gentle encouragement rather than punitive feedback.
