# EduMentorAI — Gemini TTS Free-Tier Usage & Safety Guide (Phase 3)

## 1. Current Configuration Status

- `GEMINI_API_KEY`: **NOT SET** in `.env` (must be added locally by the project owner — never paste keys into chat).
- `GEMINI_TTS_MODEL`: `gemini-3.8-flash-tts`
- `GEMINI_TTS_FALLBACK_MODEL`: `gemini-3.8-flash-lite-tts`
- `GEMINI_TTS_FREE_TIER_ONLY`: `true`
- `GEMINI_TTS_FREE_TIER_CONFIRMED`: `false` (**hard safety gate active**)
- `GEMINI_TTS_AUTO_PAID_FALLBACK`: `false`
- `GEMINI_TTS_ENABLED`: `false` (**kept disabled until project-level free-tier quota is confirmed in Google AI Studio**)

> **Important Official Documentation Discrepancy (Verified 2026-12-28):**
> - **Google Cloud Text-to-Speech docs** list free usage limit as **`Not available`** for both `gemini-3.8-flash-tts` and `gemini-3.8-flash-lite-tts`.
> - **Google AI Studio (`ai.google.dev`) docs** list `gemini-3.8-flash-tts` as `Free of charge` under project-specific rate limits (inputs may be used by Google to improve products).
> - Both models appear (`HTTP 200`) on `GET /v1beta/models` for the local key, but per-project billing tier and free-tier quotas for `gemini-3.8-flash-lite-tts` cannot be guaranteed programmatically. Therefore TTS remains safely disabled (`GEMINI_TTS_ENABLED=false`, `GEMINI_TTS_FREE_TIER_CONFIRMED=false`) to avoid unexpected charges.
- Default safety caps: `GEMINI_TTS_MAX_RPM=5`, `GEMINI_TTS_MAX_RPD=50`, `GEMINI_TTS_MAX_SEGMENT_CHARS=1200`.

## 2. Published Reference Pricing (ai.google.dev)

| Model | Through Dec 31, 2026 | Starting Jan 1, 2027 |
|---|---|---|
| `gemini-3.8-flash-tts` | `$0.50` / 1M input · `$9.00` / 1M audio output | `$1.00` / 1M input · `$18.00` / 1M audio output |
| `gemini-3.8-flash-lite-tts` | `$0.50` / 1M input · `$6.00` / 1M audio output | `$1.00` / 1M input · `$12.00` / 1M audio output |

> Google AI Studio offers a Free Tier with limited RPM/RPD (exact limits vary per project; free-tier inputs may be used by Google to improve services). **Because an API key alone cannot prove whether a billing account is linked, EduMentorAI blocks live calls until you set `GEMINI_TTS_FREE_TIER_CONFIRMED=true`.**

## 3. Quota & Billing Protection Guarantees

1. Both primary (`gemini-3.8-flash-tts`) and fallback (`gemini-3.8-flash-lite-tts`) are independently checked against RPM/RPD safety limits in `tts_usage_records`.
2. Daily quota `HTTP 429` responses (`perDay` / `daily` / `billing`) stop immediately with **zero retry loops**.
3. Identical segment narrations hit the SHA-256 `AudioCache` first — zero repeat API calls or quota consumption.
4. No automatic billing activation, plan upgrade, or credit purchase exists anywhere in code.
5. Usage visibility is available at `GET /api/v1/teaching/tts/status` and `GET /api/v1/teaching/tts/usage`.

## 4. Safe Activation Checklist

1. Create/open your Google AI Studio project and verify **no paid billing account** is attached.
2. Check your project's actual RPM/RPD quotas in AI Studio.
3. Add `GEMINI_API_KEY=...` and `GEMINI_TTS_FREE_TIER_CONFIRMED=true` to root `.env`.
4. Adjust `GEMINI_TTS_MAX_RPM` / `GEMINI_TTS_MAX_RPD` to stay comfortably below your actual project quotas.
5. Test one short call via `POST /api/v1/teaching/tts/preview` before generating a full multi-segment lesson.
