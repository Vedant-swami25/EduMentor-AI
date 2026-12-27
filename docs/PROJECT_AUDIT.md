# EduMentorAI — Project Audit Report

**Audit Date:** 2026-12-28  
**Scope:** Complete pre-implementation repository audit for Phase 1 rebuild  
**Auditor Role:** Senior Software Architect, Full-Stack Engineer, Database Architect, AI Infrastructure Engineer, QA Engineer

---

## 1. Current Folder Structure

The repository is a monorepo-style directory (no root `.git` initialized; `frontend/` contains its own `.git` initialized from Create Next App with uncommitted changes):

```text
EduMentor-AI/
├── .github/workflows/           # build.yml, ci.yml, test.yml
├── ai/                          # Standalone AI scaffolding (gemini, groq, mistral, nemotron, orchestration, prompts, schemas)
├── backend/                     # Active FastAPI backend application
│   ├── alembic/                 # Alembic config + migrations (001, 002, 003)
│   ├── app/
│   │   ├── api/v1/              # Active routes: auth, curriculum, students, health, documents, teaching
│   │   ├── core/                # config.py, logging.py, security.py
│   │   ├── db/                  # connection.py, models/, repositories/
│   │   ├── middleware/          # cors.py, errors.py, logging.py, auth.py
│   │   ├── schemas/             # auth.py, curriculum.py, document.py, student.py
│   │   ├── services/            # auth/, concept_graph/, document_processing/, learning_state/, rag/, storage/, ai_orchestrator/
│   │   ├── assessment/, auth/, checkpoints/, database/, documents/, progress/, recommendations/, roadmap/, teaching/, users/  # 0-byte empty legacy dirs
│   │   ├── config.py            # 0-byte empty stub
│   │   ├── dependencies.py      # 0-byte empty stub
│   │   └── main.py              # FastAPI entry point
│   ├── tests/                   # conftest.py, unit/test_phase2.py (empty e2e/, integration/)
│   ├── .env.example
│   ├── alembic.ini
│   ├── migration_output.sql
│   ├── pyproject.toml
│   └── requirements.txt
├── config/                      # languages.yaml (empty), models.yaml (empty), settings.yaml, subjects.yaml
├── database/                    # Legacy SQL schema/migrations/seed files (superseded by backend/alembic)
├── docs/                        # Existing architecture & future-phase documentation
├── frontend/                    # Active Next.js App Router frontend (own .git)
│   ├── e2e/                     # onboarding.spec.ts
│   ├── public/                  # SVG icons
│   ├── src/
│   │   ├── app/
│   │   │   ├── (auth)/          # login, register, forgot-password, reset-password
│   │   │   ├── (dashboard)/     # dashboard, learn, documents, teaching-room, mastery, assessment, roadmap, progress, profile, settings
│   │   │   ├── onboarding/      # Multi-step onboarding page
│   │   │   ├── globals.css
│   │   │   ├── layout.tsx
│   │   │   └── page.tsx         # Empty (returns null; middleware redirects)
│   │   ├── components/
│   │   │   ├── dashboard/       # Header.tsx, Sidebar.tsx, __tests__/DocumentsPage.test.tsx
│   │   │   ├── onboarding/      # 10 onboarding step/helper components
│   │   │   └── ui/              # Reusable UI primitives + duplicate test files
│   │   ├── lib/
│   │   │   ├── api/             # client.ts, auth.ts, curriculum.ts, learner.ts, documents.ts, roadmap.ts, teaching.ts
│   │   │   ├── auth/            # context.tsx, ThemeProvider.tsx
│   │   │   ├── hooks/           # useOnboarding.ts
│   │   │   └── types/           # index.ts, onboarding.ts
│   │   └── middleware.ts
│   ├── .env.example, .env.local # NEXT_PUBLIC_API_URL only
│   ├── package.json
│   ├── playwright.config.ts
│   ├── tsconfig.json
│   ├── vitest.config.mjs
│   └── vitest.setup.tsx
├── learning/, rag/, video/      # Standalone future-phase scaffolding directories
├── scripts/                     # cleanup.py, health_check.py, migrate.py, setup.ps1, setup.sh
├── storage/                     # Local storage directories
├── tests/                       # Top-level test stubs
├── .env, .env.example, .gitignore, LICENSE, pyproject.toml, requirements.txt  # All 1-byte empty files at root
├── docker-compose.yml
└── README.md
```

---

## 2. Current Technology Stack

| Layer | Actual Repository | Documented (README) | Local Environment |
|---|---|---|---|
| **Frontend** | Next.js `16.3.4`, React `19.2.8`, TypeScript `5`, Tailwind CSS `v4` | Next.js 15, React 19 | Node `v24.19.0`, npm `10.9.9` |
| **Forms & Validation** | `react-hook-form ^7.52.1`, `zod ^3.23.8`, `@hookform/resolvers ^3.9.0` | — | Installed |
| **Frontend Testing** | Vitest `2.0.5` (resolved `2.1.9`), Testing Library, jsdom `30.0.1`, Playwright `1.46.1` | Vitest, Playwright | Installed |
| **Backend** | Python, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic | Python 3.11+, FastAPI | Python `3.10.11` & `3.13` available; `fastapi 0.141.1`, `pydantic 2.13.5`, `sqlalchemy 2.0.54`, `alembic 1.20.0` |
| **Database** | PostgreSQL (Neon target) via `asyncpg`, `pgvector` in migration 003 | Neon PostgreSQL | `asyncpg 0.29.0`, `aiosqlite 0.22.1` installed; no `DATABASE_URL` configured locally |
| **Auth** | `python-jose[cryptography]`, `passlib[bcrypt]` | JWT + bcrypt | `python-jose 3.3.0`, `passlib 1.7.4`, `bcrypt 4.0.1` |
| **Storage** | `StorageService` ABC + `LocalStorageAdapter` + `R2StorageAdapter` (`boto3`) | Local / Cloudflare R2 | `boto3 1.35.0`; no R2 credentials configured |

**Stack compatibility note:** The existing stack already matches the preferred stack (Next.js + TypeScript + Tailwind + FastAPI + Pydantic + SQLAlchemy + Alembic + PostgreSQL/Neon + Cloudflare R2). No framework migration is needed.

---

## 3. Frontend Architecture

- **Framework:** Next.js `16.3.4` App Router under `frontend/src/app`.
- **Styling:** Tailwind CSS v4 with custom `@theme` tokens (primary indigo/violet, accent emerald, warning amber, danger rose, surface slate) and Inter font.
- **Routing groups:** `(auth)` for auth pages, `(dashboard)` for authenticated app shell, `/onboarding` for setup wizard.
- **State management:** React Context (`AuthProvider`, `ThemeProvider`, `ToastProvider`) and `useOnboarding` hook backed by `sessionStorage`.
- **API layer:** `src/lib/api/client.ts` wraps `fetch` with Bearer auth, 401 refresh retry, and exponential backoff.
- **Theme:** `ThemeProvider.tsx` attempts light/dark/system switching via `data-theme` attribute.

---

## 4. Backend Architecture

- **Entry point:** `backend/app/main.py` (`create_app()` with `lifespan`, CORS, error handlers, request logging, `/api/v1` router).
- **Active modules:**
  - `app/core/`: `config.py` (Pydantic Settings with `HealthStatus` enum), `security.py` (bcrypt + JWT), `logging.py` (structlog).
  - `app/db/`: `connection.py` (async SQLAlchemy), `models/`, `repositories/`.
  - `app/api/v1/`: `auth.py`, `curriculum.py`, `students.py`, `health.py`, plus premature Phase 2 `documents.py` and `teaching.py`.
  - `app/services/`: `auth/`, `storage/`, plus Phase 2 `ai_orchestrator/`, `document_processing/`, `rag/`, `concept_graph/`, `learning_state/`.
- **Technical debt & duplication:**
  - **10 empty legacy directories** inside `backend/app/` (`auth`, `assessment`, `checkpoints`, `database`, `documents`, `progress`, `recommendations`, `roadmap`, `teaching`, `users`) containing 63 empty (0-byte) files.
  - Empty root files (`.env`, `.env.example`, `.gitignore`, `LICENSE`, `pyproject.toml`, `requirements.txt` are 1 byte each).
  - Empty `backend/app/config.py` and `backend/app/dependencies.py`.
  - Duplicate `EducationLevel` and `BoardType` enum definitions in `app/db/models/__init__.py`, `app/db/models/user.py`, and `app/db/models/student_profile.py`.
  - Duplicated `get_current_user_id` auth helper copied across `students.py`, `documents.py`, and `teaching.py`.
  - No centralized `CurriculumService` (routes hit repositories directly and `get_concepts` bypasses curriculum repo).

---

## 5. Database Architecture

### Existing Alembic Migrations (`backend/alembic/versions/`)
1. `001_initial_schema.py`: Creates `users`, `boards`, `states`, `classes`, `subjects`, `chapters`, `topics`, `concepts`, `concept_prerequisites`, `student_profiles`, `student_strong_subjects`, `student_weak_subjects`, `student_topic_progress`, `student_concept_mastery`, `misconceptions`, `learning_events`.
2. `002_seed_data.py`: Seeds 4 boards (`CBSE`, `ICSE`, `STATE_BOARD`, `OTHER`), 36 Indian states/UTs, classes 1–12 for CBSE/ICSE/STATE_BOARD, core subjects for CBSE 1–12, ICSE 1–10 (missing 11–12!), and MH-only subjects for STATE_BOARD. **Seeds ZERO chapters, topics, or concepts.** Uses raw f-string SQL with no `state_code` column on `subjects`.
3. `003_documents_and_rag.py`: Phase 2 tables using `pgvector`. **Contains a broken type reference** (`postgresql.VECTOR(1536)` instead of `pgvector.sqlalchemy.Vector(1536)`).

### Missing Phase 1 Schema Structures
- `student_subjects` (student's enrolled/selected subjects)
- `student_preferences` (normalized preferences: learning objectives, teaching styles, available learning time, custom time, desired depth, existing knowledge, additional context, theme preference)
- `password_reset_tokens` (hashed tokens, expiry, single-use `used_at` timestamp)
- `refresh_tokens` (persistent revocation/rotation tracking via `jti` hash)
- `subjects.state_code` nullable FK to `states.code` for genuine state-scoped subjects
- `created_at` / `updated_at` timestamps on curriculum tables (`boards`, `states`, `classes`, `subjects`, `chapters`, `topics`, `concepts`)

### Portability Concern
Models use PostgreSQL-only `PGUUID` and `JSONB` types directly, preventing automated test runs on SQLite (`aiosqlite`). Switching to SQLAlchemy generic `Uuid` and `JSON().with_variant(JSONB(), "postgresql")` preserves native PostgreSQL UUID/JSONB while enabling real SQL-backed tests on SQLite when Neon credentials are not present.

---

## 6. Existing Authentication & Security Analysis

### Critical Bugs Found
1. **Broken logout & refresh revocation:** `AuthService.__init__` initializes `self._blacklisted_tokens = set()` per request. Revocations are lost immediately after the request completes.
2. **Broken forgot/reset password flow:** `forgot_password` generates a random `secrets.token_urlsafe(32)` and only prints it to stdout without storing it, while `reset_password` tries to `decode_token()` as a JWT containing `"email"`. Resetting a password can never succeed.
3. **`get_current_user` type bug:** Passes string `user_id` into `auth_service.get_profile(user_id)` which type-hints `UUID`.
4. **Logout JSON crash:** `await request.json()` fails when logout is called with an empty body.
5. **Startup crash without DB:** `init_db()` raises `ValueError("DATABASE_URL is not configured")`, preventing app startup and health checks in unconfigured environments.
6. **Shutdown bug:** `db.disconnect()` calls `asyncio.create_task(self._engine.dispose())` instead of awaiting disposal cleanly.
7. **Middleware/cookie mismatch:** `frontend/src/middleware.ts` checks `edumentor_session` cookie, which `client.ts`/`auth.ts` never set or clear. Logged-in users get redirected back to `/login`.
8. **Missing public/protected routes in middleware:** `/forgot-password` and `/reset-password` are blocked by middleware; `/` redirects straight to `/login` (no landing page); `/documents`, `/teaching-room`, and `/mastery` are missing from `PROTECTED_ROUTES`.
9. **Exception handler shadowing:** `backend/app/middleware/errors.py` defines `class ValidationError(AppError)` after importing `pydantic.ValidationError`, shadowing Pydantic's exception.
10. **JWT secret missing check:** `core/security.py` passes `settings.JWT_SECRET` (which can be `None`) directly to `jwt.encode`/`jwt.decode`.

### Security Positives
- Uses `bcrypt` via `passlib`.
- No secrets committed in source files.
- Frontend `.env.local` only holds `NEXT_PUBLIC_API_URL`.
- Password reset email existence enumeration is avoided.

---

## 7. Existing Functionality vs. Broken/Incomplete Components

### Reusable & Solid
- Frontend UI primitives: `Button`, `Input`, `EmptyState`, `ErrorState`, `LoadingSpinner`, `SearchableSelect`, `SelectableCard`, `Toast`.
- Onboarding UI components: `ProgressBar`, `StepEducationLevel`, `StepBoardSelection`, `StepSubjects`, `StepStrongSubjects`, `StepWeakSubjects`.
- Auth layout (`(auth)/layout.tsx`) and visual design tokens (`globals.css`).
- Backend `core/logging.py`, `middleware/cors.py`, `storage/interface.py`, `storage/local_adapter.py`, `storage/r2_adapter.py` foundation.

### Broken / Incomplete / Out-of-Scope
| Component | Issue |
|---|---|
| `frontend/src/lib/api/client.ts` + all API modules | Expect `{ data }` envelope and camelCase (`accessToken`); backend returns flat JSON and snake_case (`access_token`). |
| `frontend/src/lib/api/learner.ts` | Calls `/api/v1/learner/profile`; backend exposes `/api/v1/students/profile`. |
| `frontend/src/lib/api/curriculum.ts` | Sends `?class=class_10`; backend expects `?class_level=10`. |
| `frontend/src/app/page.tsx` | Returns `null`; no Landing Page exists. |
| `frontend/src/components/dashboard/Sidebar.tsx` | Only 6 items (`Dashboard`, `Learn`, `Roadmap`, `Progress`, `Assessments`, `Profile`); missing `Documents`, `Teaching Room`, `Topic Mastery`. |
| `frontend/src/app/(dashboard)/dashboard/page.tsx` | Static cards with no links, no student profile/subjects, no strong/weak indicators, no recent activity, no Start Learning → Teaching Room button. |
| `frontend/src/app/(dashboard)/learn/page.tsx` | Hardcodes `classLevel = "class_8"`, forces board selection instead of using student profile, lacks sample-data indicator, breadcrumb click pops only 1 level. |
| `frontend/src/app/(dashboard)/documents/page.tsx` | Phase 2 upload/RAG code with JSX syntax error (missing `</div>`) and duplicate `STATUS_COLORS`/`MIME_ICONS` declarations. |
| `frontend/src/app/(dashboard)/teaching-room/page.tsx` | Premature Phase 2 AI teaching implementation calling `/api/v1/teaching`. |
| `frontend/src/app/(dashboard)/roadmap/page.tsx` | Calls nonexistent `/api/v1/roadmap` and has duplicate `handleGenerate`. |
| `frontend/src/app/(dashboard)/settings/page.tsx` | Non-functional fake toggle switches (no dark mode / theme control connected). |
| `frontend/src/lib/auth/ThemeProvider.tsx` | Skips `ThemeContext.Provider` before mount (causes SSR `useTheme` crash); no anti-FOUC script in `layout.tsx`. |
| `frontend/src/app/globals.css` | Missing Tailwind v4 `@custom-variant dark` rule, so `dark:*` utilities ignore manual theme switching. |
| `frontend/vitest.config.mjs` | Points to `./vitest.setup.ts` while file is `vitest.setup.tsx` — **all 5 frontend test suites fail to load**. |
| `frontend/src/components/ui/` | Duplicate test files (`Button.test.tsx` both inside and outside `__tests__/`). |
| `backend/app/api/v1/students.py` | Passes 6 nonexistent kwargs (`teaching_style`, etc.) into `StudentProfile(...)` — crashes with `TypeError`. |
| `backend/app/api/v1/documents.py` | Mounted in Phase 1 router; references undefined `Document`, `SourceCitation`, `delete`, duplicate imports. |
| `backend/app/api/v1/teaching.py` | Mounted in Phase 1 router; premature Phase 2 AI endpoint. |
| `backend/app/db/repositories/curriculum.py` | Ignores `state_code` in `get_subjects()`. |
| `backend/tests/conftest.py` | Uses deprecated `AsyncClient(app=app)` which fails under installed `httpx 0.28.1`. |
| `backend/tests/unit/test_phase2.py` | Contains `pytest.skip()` calls and only tests Phase 2 code; zero Phase 1 tests exist. |

---

## 8. Dependency Audit

### Backend (`backend/requirements.txt`)
- **Duplicate entry:** `httpx==0.25.2` appears twice (lines 22 and 49).
- **Phase 1 violation:** `openai==1.40.0` (paid OpenAI dependency) is listed and `OPENAI_API_KEY` / `text-embedding-3-small` appear in config.
- **Unnecessary/heavy for Phase 1:** `pymupdf`, `pdfplumber`, `python-pptx`, `python-docx`, `python-magic` (fails on Windows without libmagic), `mistralai`, `google-generativeai`, `tiktoken` are Phase 2+ dependencies.
- **Version drift:** Installed environment has newer versions (`fastapi 0.141.1`, `pydantic 2.13.5`, `sqlalchemy 2.0.54`, `alembic 1.20.0`, `httpx 0.28.1`, `pytest-asyncio 0.25.3`, `ruff 0.9.0`, `mypy 1.14.1`) than pinned `requirements.txt`. We will **not** blindly upgrade everything or run `--legacy-peer-deps`; we will fix the duplicate `httpx` and remove the unused `openai` reference from Phase 1 config.
- **Missing test driver:** `aiosqlite` is installed locally and useful in dev test requirements for SQLite-backed backend tests.

### Frontend (`frontend/package.json`)
- Clean dependency list; no peer conflicts required.
- Note: `next` is `16.3.4` (README incorrectly states Next.js 15).
- `vitest` is `^2.0.5` (resolved `2.1.9`); `vitest.config.mjs` simply needs the setup path fixed to `./vitest.setup.tsx`.

---

## 9. Existing AI Integration Audit

| Provider | Location | Configured Model ID | Issue |
|---|---|---|---|
| **NVIDIA Nemotron** | `backend/app/core/config.py`, `backend/.env.example`, `providers/nemotron.py` | `config.py`: `nvidia/nemotron-3-ultra-550b-a55b` ✅<br>`.env.example`: `nemotron-3-ultra` ❌<br>`nemotron.py` fallback: `nvidia/nemotron-3-ultra` ❌ | Must lock exact model ID `nvidia/nemotron-3-ultra-550b-a55b` everywhere. |
| **Mistral** | `providers/mistral.py`, `config.py` | `mistral-large-latest` / `mistral-ocr-latest` | Phase 2 only; must not be called in Phase 1. |
| **Groq** | `providers/groq.py`, `config.py` | `llama-3.3-70b-versatile` (`.env.example`: `llama-3.1-70b-versatile`) | Phase 2 only; must not be called in Phase 1. |
| **Gemini** | `providers/gemini.py`, `config.py` | `gemini-1.5-pro` | Phase 3 TTS/support only; must not be called in Phase 1. |
| **OpenAI** | `config.py`, `.env.example` | `text-embedding-3-small` | Must be removed from Phase 1 config/defaults (no OpenAI paid dependency). |
| **AI Orchestrator** | `services/ai_orchestrator/orchestrator.py` | Actively mounted via `/api/v1/teaching` and `/api/v1/documents` | Must be unmounted in Phase 1; provide clean boundary interfaces in `app/services/interfaces.py`. |

No AI API keys are set locally and **zero AI API calls** will be made in Phase 1.

---

## 10. Credentials Required

### Phase 1
1. **Neon PostgreSQL `DATABASE_URL`** — required for live PostgreSQL database integration and Alembic migrations against Neon. (Currently `NOT_CONFIGURED` locally.)
2. **`JWT_SECRET`** — securely generated locally (`openssl rand -hex 32` or `python -c "import secrets; print(secrets.token_hex(32))"`). Never commit to git.
3. **Cloudflare R2 credentials** (`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_ENDPOINT`) — optional; required **only** if testing real R2 connectivity.

### Not Required in Phase 1
- `NVIDIA_API_KEY`, `MISTRAL_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY`.

---

## 11. Required Architectural Improvements & Recommended Phase 1 Structure

Keep the existing `backend/` and `frontend/` structure without moving the project unnecessarily:

```text
EduMentor-AI/
├── .env.example                 # Consolidated env template (updated, no secrets)
├── .gitignore                   # Updated root gitignore (covers .env, venv, node_modules, etc.)
├── docs/
│   ├── PROJECT_AUDIT.md
│   ├── PHASE_1_IMPLEMENTATION_PLAN.md
│   └── PHASE_1_COMPLETION_REPORT.md
├── backend/
│   ├── alembic/versions/
│   │   ├── 001_initial_schema.py        # Preserved (untouched)
│   │   ├── 002_seed_data.py             # Preserved (untouched)
│   │   ├── 003_documents_and_rag.py     # Preserved (untouched; note broken VECTOR ref documented)
│   │   └── 004_phase1_foundation.py     # NEW additive migration for Phase 1 tables/columns
│   ├── app/
│   │   ├── api/v1/
│   │   │   ├── __init__.py      # Mount ONLY Phase 1 routers: auth, students, curriculum, health
│   │   │   ├── deps.py          # NEW shared auth dependency (replaces duplicated helpers)
│   │   │   ├── auth.py          # Fixed register/login/logout/refresh/profile/forgot/reset
│   │   │   ├── students.py      # Fixed profile create/get/update/onboarding-status/dashboard
│   │   │   ├── curriculum.py    # Uses centralized CurriculumService
│   │   │   └── health.py        # Reports READY / NOT_CONFIGURED / ERROR cleanly
│   │   ├── core/
│   │   │   ├── config.py        # Locked nemotron-3-ultra-550b-a55b, no OpenAI default, statuses
│   │   │   ├── logging.py       # Preserved (ensure no secrets logged)
│   │   │   └── security.py      # Safe JWT secret check, token hashing, bcrypt
│   │   ├── db/
│   │   │   ├── connection.py    # Graceful unconfigured startup, proper async dispose
│   │   │   ├── seed.py          # NEW idempotent clearly-labeled sample curriculum seed
│   │   │   ├── models/          # Unified enums, portable UUID/JSON, new Phase 1 tables
│   │   │   └── repositories/    # Fixed curriculum (state-aware), student_profiles, auth_tokens, learning_events
│   │   ├── middleware/
│   │   │   ├── cors.py          # Preserved
│   │   │   ├── errors.py        # Fixed ValidationError shadowing + consistent envelope
│   │   │   └── logging.py       # Preserved
│   │   ├── schemas/             # Clean Phase 1 schemas matching frontend contracts
│   │   └── services/
│   │       ├── auth/service.py          # DB-backed refresh revocation + password reset tokens
│   │       ├── curriculum/service.py    # NEW Single Source of Truth CurriculumService
│   │       ├── interfaces.py            # NEW clean ABCs for Phases 2–5 services
│   │       └── storage/                 # StorageService + R2StorageAdapter + Local + config validation
│   └── tests/                   # Comprehensive Phase 1 unit & integration tests (SQLite async)
└── frontend/
    └── src/
        ├── app/
        │   ├── page.tsx                     # NEW polished public Landing Page
        │   ├── layout.tsx                   # Anti-FOUC theme script + ThemeProvider fix
        │   ├── globals.css                  # Tailwind v4 @custom-variant dark + full dark tokens
        │   ├── (auth)/                      # Fixed login, register, forgot-password, reset-password
        │   ├── (dashboard)/
        │   │   ├── dashboard/page.tsx       # Full Phase 1 functional dashboard
        │   │   ├── learn/page.tsx           # Full profile-aware curriculum explorer
        │   │   ├── documents/page.tsx       # Clean Phase 1 placeholder
        │   │   ├── teaching-room/page.tsx   # Clean Phase 1 placeholder
        │   │   ├── mastery/page.tsx         # Clean Phase 1 placeholder
        │   │   ├── assessment/page.tsx      # Clean Phase 1 placeholder
        │   │   ├── roadmap/page.tsx         # Clean Phase 1 placeholder
        │   │   ├── profile/page.tsx         # Connected to real backend API
        │   │   └── settings/page.tsx        # Real theme switcher (Light/Dark/System)
        │   └── onboarding/page.tsx          # Strict Phase 1 onboarding (Class 1-12 & Others)
        ├── components/dashboard/Sidebar.tsx # Exact 7 required navigation items
        ├── lib/api/                         # Unified API contract (client, auth, curriculum, student)
        ├── lib/auth/                        # Cookie-synced AuthProvider + SSR-safe ThemeProvider
        └── middleware.ts                    # Public landing/auth + all protected routes
```

### Files to Keep Untouched
- `backend/alembic/versions/001_initial_schema.py`, `002_seed_data.py`, `003_documents_and_rag.py` (never rewrite/destroy history).
- `ai/`, `rag/`, `learning/`, `video/`, `database/`, `scripts/` (historical/future-phase scaffolding; do not delete without explicit approval).
- Existing reusable UI primitives (`Button.tsx`, `Input.tsx`, `EmptyState.tsx`, `ErrorState.tsx`, `LoadingSpinner.tsx`, `SearchableSelect.tsx`, `SelectableCard.tsx`, `Toast.tsx`) except dark-mode token polish where needed.

---

## 12. Testing Strategy

1. **Backend tests (`pytest`):**
   - App startup (with and without `DATABASE_URL`).
   - Config status reporting (`READY` / `NOT_CONFIGURED` / `ERROR`), locked Nemotron model ID, no OpenAI dependency, R2 unconfigured handling.
   - Auth lifecycle: signup, duplicate email, password hashing verification, login, invalid credentials, logout (revocation persists across requests), refresh rotation & revoked rejection, forgot-password (hashed DB token, no enumeration), reset-password (valid, invalid, expired, reused), protected endpoint authorization.
   - Onboarding: Class 1–12 + CBSE/ICSE/State Board (with state selection), dynamic subject retrieval (state-scoped), strong & weak subject validation (no overlap, must belong to selected subjects), `Others` special case (skips board/state/subjects/strong/weak).
   - Curriculum APIs: boards (confirms `ICSE`, never `CISCE`), states, classes, state-aware subjects, chapters, topics, concepts, empty states, 404 handling.
   - Dashboard summary & `learning_events` persistence.
   - End-to-end API integration journey: Signup → Onboarding → DB persistence → Dashboard → Learn → Subject → Chapter → Topic → Concept.
2. **Frontend tests (`vitest`):**
   - Fix `vitest.config.mjs` setup path (`./vitest.setup.tsx`).
   - Remove/consolidate duplicate test files or keep tests clean.
   - Verify UI components, Login/Register validation, Onboarding conditional logic (`Class 1–12`, `State Board`, `Others`), Theme switching & persistence, Dashboard rendering, Learn breadcrumbs/navigation, Sidebar 7 items.
3. **Static checks & builds:**
   - Backend: `ruff check app tests`, `mypy app` (report exact output).
   - Frontend: `npm run lint`, `npx tsc --noEmit`, `npm run build`.
   - Live Neon PostgreSQL migration & real R2 connectivity: report `NOT RUN` with exact reason if credentials are not configured locally.
