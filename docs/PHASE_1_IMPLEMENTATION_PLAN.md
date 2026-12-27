# EduMentorAI — Phase 1 Implementation Plan

**Phase:** Phase 1 ONLY — Foundation, Authentication, Curriculum and Student Platform  
**Status:** Approved for immediate execution following audit (`docs/PROJECT_AUDIT.md`)

---

## Non-Negotiable Scope Boundaries

- ✅ Implement Phase 1 foundation, auth, onboarding, dashboard, 7-item sidebar, Learn curriculum navigation, theme system, storage abstraction, env config, future-phase interfaces, and tests.
- ❌ Do NOT implement or expose Phase 2 (AI teaching, OCR, RAG, document processing), Phase 3 (video, avatar, Gemini TTS), Phase 4 (assessment/adaptive recovery), or Phase 5 (full roadmap engine).
- ❌ Do NOT make AI API calls or require AI API keys.
- ❌ Do NOT depend on paid OpenAI models.
- ❌ Do NOT destroy database data or rewrite existing Alembic migrations.
- ❌ Do NOT use `pytest.skip()` to hide failures or `--legacy-peer-deps` to hide conflicts.
- ✅ Always use board name `ICSE` (never `CISCE`).
- ✅ Lock primary AI model ID as `nvidia/nemotron-3-ultra-550b-a55b`.

---

## Implementation Sequence

### Step 1: Configuration, Environment & Security Foundation
1. Update `backend/app/core/config.py`:
   - Lock `NVIDIA_API_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"`.
   - Remove `OPENAI_API_KEY` and `DEFAULT_EMBEDDING_MODEL` from Phase 1 config defaults.
   - Add clear `READY` / `NOT_CONFIGURED` / `ERROR` status reporting for `database`, `auth`, `r2`, `nvidia`, `mistral`, `groq`, `gemini`, `email` (never logging secret values).
   - Add `get_config_report()` helper.
2. Update `backend/app/core/security.py`:
   - Guard against missing `JWT_SECRET` cleanly.
   - Add `jti` claim to JWT access/refresh tokens for DB-backed revocation.
   - Add `hash_opaque_token()` (SHA-256) and `generate_opaque_token()` helpers for reset/refresh tokens.
3. Update root `.env.example`, `backend/.env.example`, and root `.gitignore` (preserving safety, zero secrets).
4. Clean up `backend/requirements.txt` duplicate `httpx` entry and comment Phase 2+ optional dependencies clearly without breaking compatibility.

### Step 2: Database Layer, Models, Migration & Sample Seed
1. Update `backend/app/db/connection.py`:
   - Allow clean startup even when `DATABASE_URL` is not configured (so `/api/v1/health` still reports `NOT_CONFIGURED` without crashing).
   - Handle SQLite URLs cleanly (no postgres-only pool args when using sqlite) while preserving Neon PostgreSQL pooling.
   - Fix `close_db()` to properly `await self._engine.dispose()`.
2. Consolidate and upgrade SQLAlchemy models (`app/db/models/`):
   - Single definition of `EducationLevel` and `BoardType` (always `ICSE`).
   - Portable `Uuid` and `JSON().with_variant(JSONB(), "postgresql")` columns.
   - Add `created_at`/`updated_at` timestamps on curriculum tables.
   - Add `state_code` nullable FK on `subjects` for state-specific State Board subjects.
   - Add `StudentSubject` (`student_subjects`), `StudentPreference` (`student_preferences`), `PasswordResetToken` (`password_reset_tokens`), `RefreshToken` (`refresh_tokens`).
   - Add `is_sample` boolean column on curriculum seedable tables (`chapters`, `topics`, `concepts`) so sample content is explicitly identifiable.
3. Add **additive** Alembic migration `backend/alembic/versions/004_phase1_foundation.py` (never modifying/dropping existing tables or history).
4. Create idempotent sample seed script `backend/app/db/seed.py`:
   - Boards: `CBSE`, `ICSE`, `STATE_BOARD`, `OTHER`.
   - Configurable Indian states & UTs list.
   - Classes 1–12 across CBSE, ICSE, STATE_BOARD.
   - Dynamic subjects by class, board, and state (e.g., Maharashtra includes Marathi; Karnataka includes Kannada; Tamil Nadu includes Tamil; ICSE includes English Language/Literature & separate Physics/Chemistry/Biology; CBSE includes NCERT-style groupings).
   - Clearly labeled **sample** chapters, topics, concepts, and concept prerequisites (e.g., CBSE Class 10 Science → Life Processes → Nutrition → Photosynthesis, Mathematics, ICSE Class 10, Maharashtra State Board Class 10).

### Step 3: Backend Services, Future Boundaries & Storage Foundation
1. Create `backend/app/services/interfaces.py` with clean abstract base classes/protocols (no fake implementations):
   - `AIOrchestrator`
   - `TeachingEngine`
   - `RAGService`
   - `AssessmentService`
   - `RoadmapService`
   - `AvatarService`
   - `VideoService`
   - `LearningStateService`
   - `StorageService` (re-exported from `app/services/storage/interface.py`)
2. Create `backend/app/services/curriculum/service.py` (`CurriculumService` — Single Source of Truth for all curriculum queries & validation).
3. Update `backend/app/services/storage/factory.py` & `r2_adapter.py`:
   - Clean `get_storage_status()` returning `READY` / `NOT_CONFIGURED` / `ERROR`.
   - Safe startup when R2 credentials are unavailable.
4. Rewrite `backend/app/services/auth/service.py`:
   - Real DB-backed `refresh_tokens` revocation & rotation.
   - Real DB-backed hashed `password_reset_tokens` (single-use, expiring).
   - Safe dev-only reset token delivery note when email credentials are unavailable (never claiming real email was sent).
   - Log auth/onboarding events to `learning_events`.
5. Fix `backend/app/services/ai_orchestrator/providers/nemotron.py` fallback model string to `nvidia/nemotron-3-ultra-550b-a55b` (not mounted in Phase 1).

### Step 4: Phase 1 Backend API Routes & Error Handling
1. Fix `backend/app/middleware/errors.py` (`ValidationError` shadowing bug + consistent JSON response handling).
2. Create `backend/app/api/v1/deps.py` for shared `get_current_user` / `get_current_user_id`.
3. Update `backend/app/api/v1/auth.py` (register, login, logout with optional body, refresh, profile, forgot-password, reset-password).
4. Update `backend/app/api/v1/students.py`:
   - `POST /api/v1/students/profile` (strict onboarding validation including `Others` special case, mutual exclusivity of strong/weak subjects, enrolled subject validation)
   - `GET /api/v1/students/profile`
   - `PATCH /api/v1/students/profile` (update theme, language, strong/weak subjects, preferences)
   - `GET /api/v1/students/profile/onboarding-status`
   - `GET /api/v1/students/dashboard` (student profile, enrolled subjects, strong/weak indicators, recent `learning_events`, placeholder recommendation slot)
5. Update `backend/app/api/v1/curriculum.py` (delegates solely to `CurriculumService`, supports `?class_level=10&board=CBSE&state=MH`, returns `is_sample` flag on chapters/topics/concepts).
6. Update `backend/app/api/v1/health.py` (reports `READY` / `NOT_CONFIGURED` / `ERROR` for DB, auth, R2, AI providers without exposing secrets; `/ready` verifies live DB query cleanly).
7. Update `backend/app/api/v1/__init__.py` to mount **ONLY** Phase 1 routers (`auth`, `students`, `curriculum`, `health`). Unmount premature Phase 2 `documents` and `teaching` routers.

### Step 5: Frontend Theme, Middleware & API Contract Alignment
1. Fix `frontend/src/app/globals.css`: add Tailwind v4 `@custom-variant dark (&:where(.dark, .dark *, [data-theme="dark"], [data-theme="dark"] *));` and clean dark-mode surface styling.
2. Fix `frontend/src/app/layout.tsx`: add inline anti-FOUC script in `<head>` respecting `localStorage("edumentor_theme")` and OS `prefers-color-scheme`, defaulting to `system`.
3. Fix `frontend/src/lib/auth/ThemeProvider.tsx`: always wrap children in `ThemeContext.Provider`, sync `.dark` class + `data-theme` attribute, persist to `localStorage`, and react to OS changes.
4. Update `frontend/src/middleware.ts`:
   - Public routes: `/`, `/login`, `/register`, `/forgot-password`, `/reset-password`.
   - Protected routes: `/dashboard`, `/learn`, `/documents`, `/teaching-room`, `/mastery`, `/assessment`, `/roadmap`, `/profile`, `/settings`, `/onboarding`.
5. Align `frontend/src/lib/api/` (`client.ts`, `auth.ts`, `curriculum.ts`, `learner.ts`, `types/index.ts`) cleanly with backend JSON contracts and sync `edumentor_session` cookie on login/register/logout/refresh failure.

### Step 6: Frontend Pages & Navigation
1. **Landing Page** (`frontend/src/app/page.tsx`): polished responsive public landing page with clear EduMentorAI positioning, Phase 1 CTA buttons (Get Started / Sign In or Go to Dashboard), theme toggle, and dark-mode support.
2. **Auth Pages** (`(auth)/login`, `register`, `forgot-password`, `reset-password`):
   - Add "Forgot password?" link on login page.
   - Ensure forgot-password honestly explains development-only token mode (never pretends real emails were sent).
   - Ensure reset-password handles valid/invalid/expired tokens cleanly.
3. **Onboarding** (`frontend/src/app/onboarding/page.tsx` + `useOnboarding.ts` + step components):
   - Class 1–12: `Class → Board (CBSE / ICSE / State Board + State) → Subjects (dynamic from API) → Strong & Weak Subjects (validated, mutually exclusive)`.
   - `Others`: skip board, state, subjects, strong subjects, and weak subjects immediately and allow completion straight to `/dashboard`.
   - Always use `ICSE` (never `CISCE`).
4. **Sidebar** (`frontend/src/components/dashboard/Sidebar.tsx`): exact 7 required items:
   1. Dashboard (`/dashboard`)
   2. Learn (`/learn`)
   3. Documents (`/documents`)
   4. Teaching Room (`/teaching-room`)
   5. Topic Mastery (`/mastery`)
   6. Assessment (`/assessment`)
   7. Learning Roadmap (`/roadmap`)
5. **Dashboard** (`frontend/src/app/(dashboard)/dashboard/page.tsx`): personalized welcome, profile summary, learning overview, enrolled subjects, strong/weak indicators, recent activity (from backend `learning_events`), recommended learning placeholder, `Start Learning` button → `/teaching-room`.
6. **Learn** (`frontend/src/app/(dashboard)/learn/page.tsx`): Board → Class → Subject → Chapter → Topic → Concept explorer powered by student profile + centralized curriculum API, clear breadcrumbs, graceful empty states, clearly marked sample-data indicator.
7. **Placeholder Pages** (`documents`, `teaching-room`, `mastery`, `assessment`, `roadmap`): clean, honest, consistent Phase 1 UI foundation/placeholder pages with zero fake functionality or broken Phase 2 API calls.
8. **Profile & Settings** (`profile/page.tsx`, `settings/page.tsx`): real profile data + working Light/Dark/System theme selector persisted to `localStorage` and backend profile.

### Step 7: Comprehensive Verification & Documentation
1. Backend tests (`pytest`), lint (`ruff check`), typecheck (`mypy`).
2. Frontend config fix (`vitest.config.mjs` → `./vitest.setup.tsx`), remove duplicate obsolete test files, write/update Phase 1 unit tests, run `vitest run`, `npm run lint`, `npx tsc --noEmit`, `npm run build`.
3. Write `docs/PHASE_1_COMPLETION_REPORT.md` with exact actual results (PASSED / FAILED / SKIPPED / NOT RUN) and Phase 2 integration points.

---

## Acceptance Criteria

1. Backend starts cleanly with or without `DATABASE_URL` and reports `READY` / `NOT_CONFIGURED` / `ERROR` without leaking secrets.
2. Full auth lifecycle (signup, login, logout, token refresh revocation, forgot/reset password, protected routes) works end-to-end against real database persistence.
3. Onboarding handles Class 1–12 (CBSE, ICSE, State Board + State, dynamic subjects, validated strong/weak subjects) and `Others` (skips all curriculum fields).
4. Dashboard displays real student profile, subjects, strong/weak tags, recent activity, recommendation placeholder, and `Start Learning` button navigating to `/teaching-room`.
5. Sidebar has the exact 7 navigation items with consistent design and working routes.
6. Learn section navigates Board → Class → Subject → Chapter → Topic → Concept with breadcrumbs, empty states, and clear sample-data labeling.
7. Light/Dark/System theme works without FOUC, defaults to System, responds to OS preference, persists across reloads, and applies across all pages.
8. Zero AI API calls, zero OpenAI dependency, Nemotron model locked to `nvidia/nemotron-3-ultra-550b-a55b`, board always `ICSE`.
9. StorageService + R2 adapter start cleanly in `NOT_CONFIGURED` state when R2 credentials are absent.
10. Automated backend & frontend tests, lint, typecheck, and production build pass (or any environment-blocked check is explicitly documented as `NOT RUN`).
