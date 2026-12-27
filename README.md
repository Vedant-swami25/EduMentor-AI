<div align="center">

<h1>EduMentorAI</h1>

<a href="#features">
  <img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=22&duration=2800&pause=1000&color=2563EB&center=true&vCenter=true&width=640&lines=Learn+Smarter.+Understand+Deeper.+Grow+Faster.;Your+Personalized+AI+Teacher+for+CBSE%2C+ICSE+%26+State+Boards.;Document+RAG+%E2%80%A2+Interactive+Checkpoints+%E2%80%A2+Adaptive+Roadmaps" alt="EduMentorAI — Learn Smarter. Understand Deeper. Grow Faster." />
</a>

<p>
  <strong>Learn Smarter. Understand Deeper. Grow Faster.</strong><br />
  An AI-powered personalized education platform built around curriculum-aligned teaching, document intelligence (RAG), local 2D teacher videos, misconception detection, adaptive recovery, and prerequisite-aware learning roadmaps.
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FastAPI-0.141%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Next.js-16.3.4-000000?style=for-the-badge&logo=nextdotjs&logoColor=white" alt="Next.js 16" />
  <img src="https://img.shields.io/badge/React-19.2.8-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React 19" />
  <img src="https://img.shields.io/badge/PostgreSQL-Neon%20%2B%20pgvector-336791?style=for-the-badge&logo=postgresql&logoColor=white" alt="Neon PostgreSQL + pgvector" />
  <img src="https://img.shields.io/badge/FFmpeg-7.1-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" alt="FFmpeg 7.1" />
</p>

<p>
  <a href="#why-edumentorai">Why EduMentorAI</a> •
  <a href="#features">Features</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#tech-stack">Tech Stack</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#testing">Testing</a> •
  <a href="#current-status--limitations">Status</a>
</p>

</div>

---

## Why EduMentorAI?

Most AI study tools behave like generic chatbots: they dump a paragraph and move on without checking whether the student actually understands the concept.

**EduMentorAI** is engineered as a structured, stateful learning platform across **CBSE, ICSE, State Board (Classes 1–12), and Independent (`Others`)** learners:

- **Curriculum-first onboarding** capturing class, board, state (for State Board), enrolled subjects, and strong/weak focus subjects.
- **Document-grounded teaching** that processes uploaded PDFs, PPTX, DOCX, TXT, and images locally before using opt-in OCR and 1024-dim `pgvector` RAG with explicit page citations.
- **Active verification, not passive watching** — interactive checkpoints pause at conceptual boundaries, evaluate answers (EN / Hindi / Hinglish), diagnose probable misconceptions with calibrated confidence, and trigger up to **3 non-repeating recovery strategies**.
- **Prerequisite-aware roadmaps** powered by a Concept Graph DAG, multi-signal mastery rules (never marking a concept mastered after one easy question), and 4-scenario time management.

> **Transparency Note:** Adaptive behavior in EduMentorAI is driven strictly by persistent student state, misconception evidence, recovery history, and curriculum prerequisites — **LLM weights are NOT retrained**.

---

## Features

| Capability | Status | Details |
|---|---|---|
| **Auth, Onboarding & Theme System** | ✅ Implemented & Verified | Signup/login/logout/refresh/forgot-reset password, 4-step Class 1–12 onboarding (1-step skip for `Others`), dynamic subjects (`CBSE`, `ICSE`, `State Board`), System/Light/Dark theme with anti-FOUC. |
| **Centralized Local Storage (`D:\EduMentorAI\`)** | ✅ Implemented & Verified | `StorageService` / `LocalStorageAdapter` with relative POSIX keys in DB, MIME/extension validation, ownership isolation, and atomic temp writes. Ready for future R2/B2/S3 adapter swap. |
| **AI Orchestrator & Locked Providers** | ✅ Implemented (see live caveats) | Custom Python orchestrator routing **NVIDIA Nemotron 3 Ultra (`nvidia/nemotron-3-ultra-550b-a55b`)** as primary brain, **Mistral** for OCR/embeddings/RAG, **Groq** for fast auxiliary tasks, with retries, timeouts, and budget guards. |
| **Document Processing & 1024-dim RAG** | ✅ Implemented & Verified | Local-first extraction (`PyMuPDF`, `pdfplumber`, `python-docx`, `python-pptx`, `Pillow`), opt-in `mistral-ocr-4-1` (`MISTRAL_OCR_ENABLED=false` default), chunk dedup, `mistral-embed` (`Vector(1024)` + HNSW), `document_only` / `general_knowledge` / `hybrid` Q&A with `[Source N]` citations. |
| **Multilingual Teaching Room** | ✅ Implemented & Verified | Structured 12-section lessons across **Basic Overview**, **For Exam**, and **Topic Mastery** in **English, Hindi (Devanagari), and Hinglish**. |
| **Local 2D AI Teacher & FFmpeg Videos** | ✅ Implemented & Verified | CPU-friendly 2D rigged avatar (`ananya_2d`, `arjun_2d`, **0 MB GPU VRAM**), `grapheme_vad_viseme` lip-sync, programmatic diagrams/graphs (native `Nirmala.ttc` Devanagari support), **FFmpeg 7.1** 16:9 H.264/AAC MP4 + WebVTT captions, `≤10 min` part splitting, Range streaming (`206`). |
| **Gemini 3.8 TTS Integration** | 🔒 Gated (Free-Tier Safety) | Supports `gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts` with SHA-256 audio cache, WAV validation, and RPM/RPD guards. Kept **disabled** (`GEMINI_TTS_ENABLED=false`, `GEMINI_TTS_FREE_TIER_CONFIRMED=false`) until per-project free-tier billing is confirmed. |
| **Interactive Checkpoints & Evaluation** | ✅ Implemented & Verified | Deterministic evaluators (MCQ, True/False, Fill-blank, Single-word, Numerical w/ tolerance, Formula equivalence) + Nemotron / honest EN-HI-Hinglish semantic fallback. |
| **Misconception Detection & Recovery** | ✅ Implemented & Verified | 9 categories with `high` / `medium` / `low` confidence (clarifying question when low) + 7 non-repeating recovery strategies capped at **3 attempts** before marking `needs_revision`. |
| **Server-Enforced Assessments** | ✅ Implemented & Verified | Live unlock checks (`403` on bypass), rejects client-supplied marks (`422`), idempotent submissions, concept breakdown, rubric review, and cross-student isolation (`404`). |
| **Concept Graph & Personalized Roadmap** | ✅ Implemented & Verified | BFS upstream prerequisites, Kahn topological ordering, 6-state anti-false-mastery engine, priority scoring, 4-scenario time planner (`very_limited`, `limited`, `sufficient`, `abundant`), and live Dashboard recommendations. |
| **Documents Library Page (`/documents`)** | ⏳ Placeholder | Document upload/inspection currently lives inside **Teaching Room**; standalone `/documents` library UI is planned post-Phase 5. |
| **Cloud Storage Adapters (R2 / B2)** | ⏳ Planned Post-Deploy | Storage interface is ready; local `D:\EduMentorAI\` is active during development. |

---

## Architecture

```mermaid
flowchart TD
    Student["Student (Browser / Mobile)"] --> Frontend["Next.js 16 + React 19 + TypeScript + Tailwind v4"]
    Frontend -->|"JWT Bearer Auth (no DB/API secrets in browser)"| API["FastAPI Backend (/api/v1)"]

    subgraph Core["FastAPI Modular Core"]
        API --> Auth["Phase 1: Auth, Onboarding & Curriculum"]
        API --> Storage["StorageService (LocalStorageAdapter)"]
        API --> Orch["Phase 2: AI Orchestrator & RAG"]
        API --> Media["Phase 3: TTS Guard, 2D Avatar, Visuals & FFmpeg 7.1"]
        API --> Learn["Phase 4: Checkpoints, Eval, Misconceptions, Recovery & Assessments"]
        API --> Intel["Phase 5: Concept Graph, Priority, Time Planner & Roadmap"]
    end

    Orch --> Nvidia["NVIDIA Nemotron 3 Ultra 550B A55B (Primary Brain)"]
    Orch --> Mistral["Mistral (mistral-embed 1024-d, opt-in OCR 4.1, Chat)"]
    Orch --> Groq["Groq (Fast Supporting Tasks)"]
    Media --> Gemini["Google Gemini TTS (3.8 Flash / Lite — Free-Tier Gated)"]

    Auth & Orch & Media & Learn & Intel --> Neon[("Neon PostgreSQL 18.7 + pgvector 0.8.7\n(Alembic head: 009_phase5_intel)")]
    Storage --> Disk[("Local File Storage\nD:\\EduMentorAI\\")]
```

---

## How the Learning Loop Works

```text
Student Profile & Onboarding
  → Curriculum / Uploaded Document RAG (1024-d pgvector)
  → Structured 12-Section Lesson (EN / Hindi / Hinglish)
  → Optional Script, 2D Avatar Video & Synchronized Captions (≤10 min parts)
  → Interactive Checkpoints (TEACH → ASK → EVALUATE)
  → Probabilistic Misconception Detection (high / medium / low confidence)
  → Adaptive Recovery (7 non-repeating strategies, max 3 attempts)
  → Unlock-Enforced, Server-Scored Assessment
  → Unified Multi-Signal Mastery State (6 explicit statuses)
  → Updated Prerequisite-Aware Learning Roadmap & Dashboard
```

---

## Tech Stack

| Layer | Technologies Actually Used |
|---|---|
| **Frontend** | Next.js `16.3.4` (Turbopack), React `19.2.8`, TypeScript, Tailwind CSS v4, Vitest, Testing Library, Playwright |
| **Backend** | Python `3.10+`, FastAPI `0.141+`, Pydantic v2, SQLAlchemy `2.0` (async), Alembic `1.20+`, `httpx`, `asyncpg`, `aiosqlite` |
| **Database** | Neon PostgreSQL `18.7` + `pgvector 0.8.7` (HNSW cosine index for `Vector(1024)`) |
| **AI Providers** | NVIDIA Integrate (`nvidia/nemotron-3-ultra-550b-a55b`), Mistral (`mistral-embed`, `mistral-ocr-4-1`, `mistral-small-latest`), Groq (`llama-3.3-70b-versatile`), Google Gemini (`gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts`) |
| **Documents & RAG** | `PyMuPDF` (`fitz`), `pdfplumber`, `python-docx`, `python-pptx`, `Pillow`, custom boundary-aware chunker + lexical/cosine reranker |
| **Audio & Video** | `imageio-ffmpeg` (**FFmpeg `7.1-essentials_build`**), Pillow/NumPy 2D rigged avatar renderer, grapheme+VAD viseme lip-sync, WebVTT, native `Nirmala.ttc` Devanagari font |
| **Storage** | Centralized local filesystem (`D:\EduMentorAI\`) behind `StorageService` (relative POSIX keys; zero binaries in PostgreSQL) |
| **Tooling** | `pytest`, `pytest-asyncio`, `ruff`, `mypy`, `eslint`, GitHub Actions (`.github/workflows/`) |

---

## Screenshots & Demo

No fabricated screenshots are included. To add real captures after launching the app locally, save PNGs under `docs/screenshots/` and link them below:

- `Landing Page` — *placeholder (`docs/screenshots/landing.png`)*
- `Dashboard` — *placeholder (`docs/screenshots/dashboard.png`)*
- `Teaching Room` — *placeholder (`docs/screenshots/teaching-room.png`)*
- `AI Teacher Video & Live 2D Avatar` — *placeholder (`docs/screenshots/ai-teacher.png`)*
- `Interactive Checkpoints & Recovery` — *placeholder (`docs/screenshots/checkpoints.png`)*
- `Assessment & Review` — *placeholder (`docs/screenshots/assessment.png`)*
- `Topic Mastery` — *placeholder (`docs/screenshots/mastery.png`)*
- `Learning Roadmap` — *placeholder (`docs/screenshots/roadmap.png`)*

---

## Project Structure

```text
EduMentor-AI/
├── backend/
│   ├── alembic/versions/            # 001..009 additive migration chain
│   ├── app/
│   │   ├── ai/
│   │   │   ├── avatar/              # 2D avatar personas, renderer & viseme lip-sync
│   │   │   ├── documents/           # Local-first parser, classifier, structure, chunker
│   │   │   ├── intelligence/        # Concept Graph, priority engine & roadmap builder
│   │   │   ├── learning/            # Evaluator, misconceptions, recovery, assessments, state
│   │   │   ├── orchestrator/        # Central orchestrator, router, registry, usage tracker
│   │   │   ├── providers/           # NVIDIA, Mistral, Groq provider adapters
│   │   │   ├── rag/                 # 1024-d embeddings, pgvector store, reranker, citations
│   │   │   ├── teaching/            # Student context, 12-section lesson planner/generator
│   │   │   ├── tts/                 # Gemini 3.8 TTS, free-tier guard, cache, validator
│   │   │   ├── video/               # Script builder, FFmpeg 7.1 composer, WebVTT, jobs
│   │   │   └── visuals/             # Subject-aware slides, formulas, flowcharts, graphs
│   │   ├── api/v1/                  # Auth, students, curriculum, files, teaching, media, learning, assessments, intelligence, health
│   │   ├── core/                    # Settings, JWT/bcrypt security, logging
│   │   ├── db/models/               # Portable SQLAlchemy 2.0 models (53 live tables on Neon)
│   │   ├── schemas/                 # Strict Pydantic v2 contracts
│   │   └── services/                # Auth, Curriculum & StorageService (LocalStorageAdapter)
│   └── tests/                       # 51 unit + integration tests (phases 1–5 + storage)
├── frontend/
│   └── src/
│       ├── app/                     # Landing, (auth), onboarding, (dashboard) routes (19/19)
│       ├── components/              # UI primitives, Sidebar, MediaTeacherPanel, InteractiveCheckpoints
│       ├── lib/                     # Typed API clients, auth & theme context, hooks
│       └── __tests__/               # 27 Vitest unit/component tests
├── docs/                            # Phase 1–5 audits, architecture docs & completion reports
├── .env.example                     # Safe environment variable template (zero secrets)
├── docker-compose.yml
└── README.md
```

---

## Quick Start

### Prerequisites
- Python **3.10+** (verified on `3.10.11`)
- Node.js **20+** & npm
- A **Neon PostgreSQL** database (with `pgvector` support)
- Windows `D:\EduMentorAI\` directory (or set `LOCAL_STORAGE_ROOT` to your preferred non-repo drive)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the repository root and fill in your values locally (**never commit `.env`**):

```bash
cp .env.example .env
```

Generate a strong `JWT_SECRET` locally:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 2. Backend Setup & Migrations

```bash
cd backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Linux/macOS:
# source venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Health check: `http://localhost:8000/api/v1/health`
- Interactive OpenAPI docs: `http://localhost:8000/docs`

### 3. Frontend Setup

```bash
cd frontend
npm install
# Create frontend/.env.local with:
# NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:3000`.

---

## Environment Variables

> External AI APIs may incur charges depending on your provider plan, account credits, and quota. EduMentorAI keeps paid OCR (`MISTRAL_OCR_ENABLED=false`) and unverified TTS (`GEMINI_TTS_ENABLED=false`) **off by default**.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `DATABASE_URL` | **Yes** | — | Neon pooled PostgreSQL URL (app runtime) |
| `DATABASE_URL_UNPOOLED` | **Yes** (for Alembic) | — | Neon direct PostgreSQL URL (migrations) |
| `JWT_SECRET` | **Yes** | — | Signing key (min 32 chars) |
| `STORAGE_BACKEND` | No | `local` | Active storage adapter |
| `LOCAL_STORAGE_ROOT` | No | `D:\EduMentorAI` | Centralized storage root outside source code |
| `NVIDIA_API_KEY` | Live lessons/eval | — | Locked `nvidia/nemotron-3-ultra-550b-a55b` |
| `MISTRAL_API_KEY` | Live RAG/OCR | — | `mistral-embed` (`1024`-d), opt-in `mistral-ocr-4-1` |
| `MISTRAL_OCR_ENABLED` | No | `false` | Safety flag preventing automatic paid OCR |
| `GROQ_API_KEY` | Optional | — | Fast supporting tasks (`llama-3.3-70b-versatile`) |
| `GEMINI_API_KEY` | Optional | — | Gemini 3.8 TTS |
| `GEMINI_TTS_ENABLED` | No | `false` | Disabled until free-tier quota is confirmed |
| `GEMINI_TTS_FREE_TIER_ONLY` | No | `true` | Blocks paid-only operation |
| `GEMINI_TTS_FREE_TIER_CONFIRMED` | No | `false` | Explicit owner confirmation gate |
| `GEMINI_TTS_AUTO_PAID_FALLBACK` | No | `false` | Never auto-switches to paid tier |
| `NEXT_PUBLIC_API_URL` | **Yes** (`frontend/.env.local`) | `http://localhost:8000` | Backend base URL |

---

## Testing

```bash
# Backend (51 unit + integration tests across Phases 1–5 + storage)
cd backend
python -m pytest tests/unit/test_phase1_config.py tests/unit/test_phase2_orchestrator_and_docs.py tests/unit/test_phase3_tts_and_avatar.py tests/unit/test_phase4_learning_engines.py tests/unit/test_phase5_intelligence.py tests/integration/test_phase1_api.py tests/integration/test_local_storage.py tests/integration/test_phase2_teaching_api.py tests/integration/test_phase3_media_api.py tests/integration/test_phase4_api.py tests/integration/test_phase5_api.py -v

# Backend lint
python -m ruff check app/ai app/api/v1 app/schemas app/db/models app/core

# Frontend (27 Vitest tests + TypeScript + ESLint + production build)
cd ../frontend
npm run test:run
npx tsc --noEmit
npm run lint
npm run build
```

---

## Security

- JWT authentication with hashed refresh tokens & single-use hashed password reset tokens.
- Owner-isolated database queries on every document, audio/video asset, checkpoint, assessment, recovery session, mastery record, and roadmap (`401` unauthenticated, `404` cross-student).
- Server-enforced assessment unlock checks (`403`) and strict `extra="forbid"` rejection of client-supplied scores (`422`).
- Zero database credentials, API keys, or raw local filesystem paths exposed to the frontend; `.env` and `.env.local` are gitignored.
- Executable uploads blocked, MIME/extension validated, and path traversal rejected inside `LocalStorageAdapter`.

---

## Current Status & Limitations

- **All 5 development phases implemented & verified offline** (`51/51` backend tests, `27/27` frontend tests, `tsc`, `eslint`, `ruff`, `next build` on `19/19` routes).
- **Live Neon PostgreSQL `18.7` (`pgvector 0.8.7`)** migrated to **`009_phase5_intel (head)`** and verified with live health, curriculum, signup/onboarding (`education_level='others'`), and 1024-dim cosine similarity checks.
- **External provider status as of 2026-12-28:**
  - `Mistral` (`mistral-embed`): **Live `HTTP 200`, 1024-d verified**. (`mistral-small-latest` hit free-tier `429`.)
  - `NVIDIA` (`nvidia/nemotron-3-ultra-550b-a55b`): Key authenticates (`200` on `/models`), serverless inference returned **`HTTP 404`** for current account — deterministic fallbacks run cleanly until account access is enabled.
  - `Groq` (`llama-3.3-70b-versatile`): Key authenticates (`200` on `/models`), model returned **`HTTP 404`** on current account catalog.
  - `Gemini TTS` (`gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts`): Both visible on `GET /v1beta/models` (`200`). Kept **disabled** (`GEMINI_TTS_ENABLED=false`, `GEMINI_TTS_FREE_TIER_CONFIRMED=false`) because Google Cloud TTS lists free usage as `Not available` while Google AI Studio docs mention project-limited free usage.
- **Not yet production-ready:** Requires credential rotation (if keys were shared during setup), live Nemotron/Groq/TTS account resolution, rate limiting / production observability, standalone `/documents` library page, and post-deployment cloud object storage (R2/B2/S3).

---

## Documentation Index

- **Phase Reports:** [Phase 1](docs/PHASE_1_COMPLETION_REPORT.md) • [Phase 2](docs/PHASE_2_COMPLETION_REPORT.md) • [Phase 3](docs/PHASE_3_COMPLETION_REPORT.md) • [Phase 4](docs/PHASE_4_COMPLETION_REPORT.md) • [Phase 5](docs/PHASE_5_COMPLETION.md)
- **Architecture:** [Final Architecture](docs/FINAL_ARCHITECTURE.md) • [AI Orchestrator](docs/AI_ORCHESTRATOR_ARCHITECTURE.md) • [RAG Pipeline](docs/RAG_PIPELINE.md) • [Document Processing](docs/DOCUMENT_PROCESSING.md) • [TTS](docs/TTS_ARCHITECTURE.md) • [Gemini Free-Tier Safety](docs/GEMINI_TTS_USAGE.md) • [Avatar & Lip-Sync](docs/AVATAR_ARCHITECTURE.md) • [Video Pipeline](docs/VIDEO_GENERATION_PIPELINE.md) • [Media Storage](docs/MEDIA_STORAGE.md) • [Interactive Learning](docs/INTERACTIVE_LEARNING_ARCHITECTURE.md) • [Answer Evaluation](docs/ANSWER_EVALUATION_ENGINE.md) • [Misconceptions](docs/MISCONCEPTION_DETECTION.md) • [Adaptive Recovery](docs/ADAPTIVE_RECOVERY_ENGINE.md) • [Assessments](docs/ASSESSMENT_SYSTEM.md) • [Concept Graph](docs/CONCEPT_GRAPH.md) • [Learning Intelligence](docs/LEARNING_INTELLIGENCE.md) • [Roadmap Engine](docs/ROADMAP_ENGINE.md)

---

## License

A `LICENSE` file exists at the repository root but is currently empty. Please choose and populate a license (e.g., MIT or Apache-2.0) before public distribution.

## Acknowledgements

Built with FastAPI, Next.js, React, Tailwind CSS, SQLAlchemy, Alembic, Neon PostgreSQL, `pgvector`, FFmpeg (`imageio-ffmpeg`), PyMuPDF, Pillow, NVIDIA Integrate, Mistral AI, Groq, and Google Gemini API.
