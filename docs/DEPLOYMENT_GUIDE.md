# EduMentorAI — Deployment Guide & Hosting Recommendations

> **No public deployment has been performed and no paid services have been activated.** This guide prepares the architecture for future deployment once you approve hosting choices.

## 1. Recommended Hosting Architecture (Free-Tier Friendly Starting Points)

| Layer | Recommended Option | Free-Tier Trade-offs / Paid Triggers |
|---|---|---|
| **Frontend (`Next.js 16`)** | Vercel (Hobby) or Netlify | Easy Next.js support; commercial/bandwidth limits apply — check current official pricing before launch |
| **Backend (`FastAPI`)** | Container host (Render, Fly.io, Railway, or self-hosted VPS) | Free/hobby tiers often sleep or have ephemeral disks + small RAM — unsuitable for heavy FFmpeg rendering or local `D:\` persistence |
| **Database (`PostgreSQL + pgvector`)** | **Existing Neon PostgreSQL** (`009_phase5_intel`) | Serverless scale-to-zero cold starts; storage/compute quotas apply on free plan |
| **Media Storage** | Migrate `LocalStorageAdapter` → Cloudflare R2 / Backblaze B2 / S3 | Eliminates `D:\EduMentorAI\` single-host limitation before containerizing |
| **Background Worker** | Dedicated worker + Redis / Upstash Queue | Needed before running concurrent FFmpeg video jobs in production |

*Verify current official pricing pages and free-tier quotas for every provider before creating resources or enabling billing.*

## 2. Production Environment Checklist

Set these in your deployment secret manager (never commit `.env`):
- `APP_ENV=production`
- `DEBUG=false` (hides `/docs`, `/redoc`, and raw stack/DB errors)
- `FRONTEND_URL=https://<your-frontend-domain>` (enables strict CORS without localhost)
- `DATABASE_URL` (pooled Neon URL with `?sslmode=require`)
- `DATABASE_URL_UNPOOLED` (direct Neon URL for Alembic migrations)
- `JWT_SECRET` (freshly rotated 32+ byte random string)
- `MISTRAL_OCR_ENABLED=false` (enable only after reviewing OCR cost)
- `GEMINI_TTS_ENABLED=false` / `GEMINI_TTS_FREE_TIER_ONLY=true` / `GEMINI_TTS_AUTO_PAID_FALLBACK=false` (keep off until billing tier verified)
- Frontend: `NEXT_PUBLIC_API_URL=https://<your-backend-domain>`

## 3. Database Migration & Rollback Procedure

```bash
# Always back up / create a Neon branch snapshot before migrating production!
cd backend
alembic current
alembic upgrade head

# Rollback one revision if required (verify downgrade safety first!)
alembic downgrade -1
```

## 4. Health Checks

- Liveness: `GET /api/v1/health/live` (process alive, no DB round-trip)
- Readiness: `GET /api/v1/health/ready` (verifies live Neon DB connectivity)
- Config overview (no secrets): `GET /api/v1/health`

## 5. GitHub Repository Note

Before pushing, confirm the existing GitHub repository URL (`origin` remote was absent on both root and `frontend/` local repos during audit). Never force-push or commit `.env`.
