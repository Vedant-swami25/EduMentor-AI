# EduMentorAI — AI Provider & Environment Configuration (Phase 2)

## 1. Environment File Locations

`backend/app/core/config.py` reads variables from:
1. `<repo-root>/.env`
2. `<repo-root>/backend/.env`

**Security rules:**
- Never commit `.env` or `.env.local` (both are gitignored).
- Never print API keys, tokens, or `DATABASE_URL` credentials in logs or API responses.
- Never paste API keys into chat; configure them locally in `.env`.

## 2. Phase 2 Environment Variables

### Locked AI Providers

| Variable | Default / Locked Value | Required in Phase 2? | Notes |
|---|---|---|---|
| `NVIDIA_API_KEY` | *(unset)* | Yes, for live Nemotron lessons & Q&A | Primary reasoning brain |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` | Default set | OpenAI-compatible NVIDIA Integrate endpoint |
| `NVIDIA_MODEL` | `nvidia/nemotron-3-ultra-550b-a55b` | Locked | Do not silently downgrade or swap |
| `MISTRAL_API_KEY` | *(unset)* | Yes, for live embeddings / OCR | Document & RAG specialist |
| `MISTRAL_BASE_URL` | `https://api.mistral.ai/v1` | Default set | Official Mistral API |
| `MISTRAL_OCR_MODEL` | `mistral-ocr-4-1` | Default set | Locked OCR specialist model ID |
| `MISTRAL_EMBEDDING_MODEL` | `mistral-embed` | Default set | Confirmed 1024-dim embedding model |
| `MISTRAL_EMBEDDING_DIM` | `1024` | Locked to match DB schema | Matches `Vector(1024)` in migration `006` |
| `MISTRAL_CHAT_MODEL` | `mistral-small-latest` | Default set | Confirmed via `docs.mistral.ai` |
| `MISTRAL_OCR_ENABLED` | `false` | Optional (opt-in) | **Safe default `false`** — prevents unintended paid OCR calls |
| `GROQ_API_KEY` | *(unset)* | Optional (fast support tasks) | Auxiliary classification / rewrites |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Default set | Official Groq OpenAI-compatible endpoint |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Default set | Confirmed via `console.groq.com` |
| `GEMINI_API_KEY` | *(unset)* | **No** (Phase 3 only) | Reserved for future TTS & multimodal features |

### Reliability, RAG & Cost Controls

| Variable | Default | Purpose |
|---|---|---|
| `AI_REQUEST_TIMEOUT_SECONDS` | `90.0` | HTTP timeout for NVIDIA/Mistral (Groq capped at 30s) |
| `AI_MAX_RETRIES` | `2` | Retries on HTTP 429, 5xx, timeout, and network errors |
| `RAG_CHUNK_SIZE_TOKENS` | `450` | Semantic chunk target size |
| `RAG_CHUNK_OVERLAP_TOKENS` | `75` | Paragraph overlap budget |
| `RAG_TOP_K` | `6` | Max retrieved chunks per query |
| `RAG_SIMILARITY_THRESHOLD` | `0.25` | Minimum cosine similarity for grounded results |
| `AI_MAX_DAILY_REQUESTS` | `200` | Daily rolling 24h request cap |
| `AI_MAX_OCR_PAGES_PER_DOC` | `50` | Per-document OCR page limit |
| `AI_MAX_ESTIMATED_DAILY_COST_USD` | `2.00` | Rolling 24h **estimated** spend cap |

### Storage & Database

| Variable | Default | Notes |
|---|---|---|
| `STORAGE_BACKEND` | `local` | Uses `LocalStorageAdapter` |
| `LOCAL_STORAGE_ROOT` | `D:\EduMentorAI` | Do not point to `C:\` |
| `MAX_UPLOAD_SIZE_MB` | `50` | Upload cap enforced before writing to disk |
| `DATABASE_URL` | *(unset)* | Neon pooled PostgreSQL URL (app runtime) |
| `DATABASE_URL_UNPOOLED` | *(unset)* | Neon direct URL (Alembic migrations) |
| `JWT_SECRET` | *(unset)* | Minimum 32 chars required |

## 3. Cost Estimation Disclaimer

`ai_usage_logs.estimated_cost_usd` uses conservative reference rates in `backend/app/ai/orchestrator/usage_tracker.py`:
- `nvidia`: `$0.50` / 1M input, `$1.50` / 1M output
- `mistral`: `$0.20` / 1M input, `$0.60` / 1M output, `$0.10` / 1M embed tokens, `$0.002` / OCR page
- `groq`: `$0.59` / 1M input, `$0.79` / 1M output

These numbers are **budget-guard estimates only**, not exact provider billing statements. Free tiers/playgrounds may still incur charges or rate limits once keys are attached; always check each provider's billing dashboard.

## 4. Runtime Verification Endpoints

Authenticated endpoints expose safe status metadata with **zero secret values**:
- `GET /api/v1/health` — overall Phase 2 config health (`READY` / `NOT_CONFIGURED` / `ERROR`)
- `GET /api/v1/teaching/providers/status` — live configuration status per provider (`nvidia`, `mistral`, `groq`)
- `GET /api/v1/teaching/usage/summary` — rolling 24h request/token/OCR/estimated-cost totals and configured limits
