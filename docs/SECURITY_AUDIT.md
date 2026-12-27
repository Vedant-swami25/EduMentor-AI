# EduMentorAI — Security Audit Report

**Date:** 2026-12-28

## 1. Controls Verified

| Area | Control Implemented | Status |
|---|---|---|
| **Password Hashing** | `bcrypt` via `passlib` (verified round-trip unit test) | ✅ |
| **JWT & Sessions** | `HS256` with 64-char hex secret (`secrets.token_hex(32)`), explicit `ExpiredSignatureError` handling, hashed refresh tokens & single-use hashed password reset tokens | ✅ |
| **Auth Abuse Protection** | `AuthRateLimitMiddleware` (30 POST req/min/IP on `/auth/{login,register,forgot-password,reset-password}`) + `Cache-Control: no-store` | ✅ |
| **Browser Hardening Headers** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, HSTS in `production` | ✅ |
| **CORS** | Explicit allowlist (`FRONTEND_URL` only in production; localhost added only when `is_development`), restricted methods & headers | ✅ |
| **Error Leakage Prevention** | `SQLAlchemyError`, `RuntimeError`, and generic `Exception` handlers mask raw details when `DEBUG=false` | ✅ |
| **Student Data Isolation** | `user_id` ownership checked on documents, RAG vector SQL, audio/video streams, jobs, checkpoints, assessments, recovery, mastery, and roadmap (`401` unauthenticated, `404` cross-student) | ✅ |
| **Assessment Integrity** | Live server unlock check (`403` bypass), `extra="forbid"` rejects client-supplied scores (`422`), idempotent submissions | ✅ |
| **File Upload Safety** | Extension allowlist, executable blocklist (`.exe`, `.sh`, `.py`, etc.), MIME validation, 50 MB cap, UUID filenames, strict POSIX relative keys preventing path traversal & `D:\` exposure | ✅ |
| **Secret Management** | Zero hardcoded keys in source, `.env` and `.env.local` gitignored, `*.mp4` / `*.wav` / `*.webm` excluded in `.gitignore`, no secret values printed in logs or health endpoints | ✅ |

## 2. Open Security Action Items Before Public Launch

1. **Rotate Credentials:** Neon database password and provider API keys (NVIDIA, Mistral, Groq, Gemini) were pasted during local setup — rotate/regenerate all of them before any public deployment.
2. **Distributed Rate Limiting:** Replace the single-process in-memory auth limiter with Redis/Upstash if running multiple backend workers/replicas.
3. **Password Reset Email Delivery:** Currently uses a safe development-only token workflow (`email: NOT_CONFIGURED`); configure a verified transactional email provider before launch.
4. **CSP Header:** Configure a strict Content-Security-Policy header on the frontend host once deployment domains are finalized.
5. **Security Dependency Scan:** Run `pip-audit` and `npm audit` regularly inside CI (`.github/workflows/`).
