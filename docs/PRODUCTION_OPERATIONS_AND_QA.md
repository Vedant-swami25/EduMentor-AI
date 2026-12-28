# EduMentorAI — Production Operations, Backup, Licensing & Browser QA

## 1. Local vs. External Services Matrix

| Capability | Runs Locally? | External Dependency |
|---|---|---|
| Voice synthesis (TTS) | Yes (`Oomni/mithi-v1-edge`, `44.26 MB`) | None |
| Speech recognition (STT) | Yes (`faster-whisper-small` INT8, `463.69 MB`) | None |
| Printed PDF/image OCR | Yes (PyMuPDF + OpenCV + Tesseract `eng`/`hin`) | None |
| 2D Avatar & Video Rendering | Yes (PIL + FFmpeg) | None |
| AI Lessons, Q&A, Reasoning | No | NVIDIA API (`nvidia/nemotron-3.5-super-vl-120b-a12b`) |
| Document Embeddings & Reranking | No | Jina AI API (`jina-embeddings-v5-text-small`, `jina-reranker-v3.5`) |
| Database | No | Neon Lakebase PostgreSQL + `pgvector` |
| Password Reset Email | Optional | Configured SMTP (`SMTP_HOST`, `SMTP_FROM`) |

## 2. Database Backup & Restore (Neon PostgreSQL)

```bash
# Logical backup (direct/unpooled URL recommended)
pg_dump "$DATABASE_URL_UNPOOLED" --format=custom --no-owner -f edumentorai_$(date +%F).dump

# Restore to a clean target branch/database
pg_restore --no-owner --dbname="$TARGET_DATABASE_URL" edumentorai_YYYY-MM-DD.dump

# Schema check
cd backend && alembic current && alembic upgrade head
```

Never run destructive resets against production branches. Use Neon branching to test migrations before promoting.

## 3. Manual Browser Microphone QA Checklist

Automated Python tests verify WAV decoding and local Whisper STT, **not** live browser `MediaRecorder` behavior. Verify manually before release:

1. **Permission Grant:** Click **Mic** in Teaching Room follow-up chat → grant browser mic access → confirm timer increments (`Stop (00:xx)`).
2. **Permission Denial:** Block microphone permission in browser settings → click **Mic** → confirm friendly error message appears and text input remains usable.
3. **Cancel Recording:** Record 2s → click **Cancel** → confirm mic indicator turns off (tracks stopped) and no API request fires.
4. **English / Hindi / Hinglish / Marathi:** Record 4–6s spoken questions → click **Stop** → confirm `"Listening..."` state resolves into transcribed text inside the composer.
5. **Silence / Background Noise:** Record 2s of silence → confirm friendly `"couldn't hear speech clearly"` message.
6. **Playback & Interrupt:** Click **Listen** on a teacher reply → confirm audio plays → click **Stop** or start **Mic** → confirm playback stops immediately.
7. **Cross-browser:** Verify WebM/Opus (Chrome/Edge/Firefox) and MP4/AAC fallback (Safari).

## 4. Third-Party Licensing & Commercial Gate

| Dependency | License | Commercial Production Status |
|---|---|---|
| `Oomni/mithi-v1-edge` | Apache-2.0 | Permitted |
| `Systran/faster-whisper-small` | MIT | Permitted |
| Tesseract OCR (`eng`/`hin`) | Apache-2.0 | Permitted |
| **PyMuPDF (`fitz`)** | **AGPL-3.0** | **Requires commercial license OR swap to MIT/BSD PDF reader (`pypdf`/`pdfplumber`) for closed-source commercial hosting** |
| **Jina AI v5 Embeddings / v3.5 Reranker** | **CC-BY-NC-4.0 weights** | **Non-commercial weights; commercial production requires Jina AI paid managed API terms (free trial does not grant commercial rights)** |
| NVIDIA Integrate Free Endpoint | Developer TOS | Free endpoint not guaranteed for production SLA |
| Groq Free Plan | Free Tier (`100` req / `8000` TPM) | Not sized for multi-user production |

## 5. Multi-Worker Security & Observability Notes

- **Rate limiting:** Current `AuthRateLimitMiddleware` enforces per-user/IP sliding windows on auth, lessons, Q&A, uploads, STT, TTS, and video jobs in memory. For multi-worker deployments, back counters with `REDIS_URL`.
- **Auth cookies:** Frontend currently keeps JWT tokens in `localStorage` with a session marker cookie for Next.js `proxy.ts` routing; server-side FastAPI JWT validation is authoritative. Migrating to HttpOnly `Secure` `SameSite=Lax` cookies is recommended when serving frontend and backend under a shared production domain.
- **Health checks:** `/api/v1/health/live` (process liveness), `/api/v1/health/ready` (database connectivity), `/api/v1/health` (service configuration summary, never exposes secrets).
- **Logs:** Structured JSON/key-value logs with `X-Correlation-ID` headers; never log API keys, passwords, raw reset tokens, or student audio.
