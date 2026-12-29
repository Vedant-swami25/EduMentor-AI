<div align="center">

<h1>EduMentorAI</h1>

<p>
  <strong>Personalized AI-powered education platform built for structured, syllabus-aligned learning.</strong>
</p>

<p>
  <img src="https://img.shields.io/badge/Next.js-16.3.4-0A0E14?style=flat-square&logo=nextdotjs&logoColor=D4AF37" alt="Next.js 16.3.4" />
  <img src="https://img.shields.io/badge/React-19.2.8-0A0E14?style=flat-square&logo=react&logoColor=61DAFB" alt="React 19.2.8" />
  <img src="https://img.shields.io/badge/FastAPI-0.115.0-0A0E14?style=flat-square&logo=fastapi&logoColor=009688" alt="FastAPI 0.115.0" />
  <img src="https://img.shields.io/badge/PostgreSQL-Neon%20%2B%20pgvector-0A0E14?style=flat-square&logo=postgresql&logoColor=336791" alt="Neon PostgreSQL + pgvector" />
  <img src="https://img.shields.io/badge/Docker-Compose-0A0E14?style=flat-square&logo=docker&logoColor=2496ED" alt="Docker Compose" />
</p>

<p>
  <a href="#project-overview">Overview</a> ·
  <a href="#key-features">Features</a> ·
  <a href="#technology-stack">Tech Stack</a> ·
  <a href="#system-architecture">Architecture</a> ·
  <a href="#installation-and-setup">Setup</a> ·
  <a href="#environment-variables">Environment</a> ·
  <a href="#license">License</a>
</p>

</div>

---

## Project Overview

**EduMentorAI** is a full-stack personalized learning platform designed to act like a structured subject tutor rather than a generic chatbot.

**Problem it solves:** Students often struggle to get clear, level-appropriate explanations tied to their actual school board, class, textbooks, and preferred language. Generic Q&A tools rarely combine uploaded study materials, structured notes, narrated visual lessons, comprehension checks, and focused revision plans in one place.

**Intended users:** School students (Classes 1–12 across CBSE, ICSE, and State Boards), students who have completed 12th grade, Engineering students, and independent learners.

**Educational purpose:** Help learners understand concepts step by step from either their own uploaded study material or any entered topic—through structured notes, narrated animated video lessons in English, Hindi, Hinglish, or Marathi, interactive checkpoints, assessments, mastery tracking, and personalized study roadmaps.

<div align="center">
  <img src="docs/assets/teaching-studio-preview.png" alt="EduMentorAI Teaching Studio classroom frame with animated teacher and Probability diagram" width="680" />
</div>

---

## Key Features

- **Student Registration & Authentication** — Email/password registration, JWT-based sign-in, password reset endpoints (optional SMTP email delivery), and protected dashboard routes.
- **Education Profile & Board/Class Selection** — Onboarding flow capturing education level, board, state (for State Board), enrolled subjects, strong/weak subjects, and preferred language.
- **CBSE, ICSE & State Board Support** — Board- and class-aware curriculum defaults and subject loading (plus post-12th, Engineering, and Other Educational Streams).
- **Textbook Library (`/learn`)** — Searchable catalogue of official textbook links and syllabus metadata filtered by board, state, class, subject, medium, and academic year, with a chapter reader modal and copyright-safe external links (no unauthorized redistribution of copyrighted PDFs).
- **Teaching Room (`/teaching-room`)** — Two core learning workflows:
  - **Upload a Topic** — Upload PDFs (text or scanned), PPTX, DOCX, TXT, or images; extract structure; ask grounded questions; and generate lessons from selected topics.
  - **Learn a Topic** — Enter a topic, pick class/board/subject/language/teacher/voice, and start generating study notes and a narrated video lesson in parallel.
- **AI-Generated Study Notes** — Structured lessons containing title, learning objectives, simple and detailed explanations, definitions, formulas, key concepts, step-by-step breakdowns, examples, real-world applications, common mistakes, summary, and suggested next topic. Supports **English**, **Hindi** (Devanagari), **Marathi** (Devanagari), and dual-script **Hinglish**, with strict script validation so Hindi/Marathi requests do not silently fall back to English.
- **AI-Generated Video Lessons** — Automated teaching script creation, educational diagrams and slides with Devanagari (`Noto Sans Devanagari` + HarfBuzz/Raqm) and Latin/math typography, animated 2D teacher personas, FFmpeg MP4 composition, and separate toggleable WebVTT Closed Captions (`CC`, off by default).
- **Teacher Voice & Language Selection** — Local self-hosted voices with dynamic language-based filtering, language-specific defaults, automatic replacement of incompatible selections, and backend compatibility validation.
- **Interactive Video Checkpoints** — Comprehension questions linked to lesson timestamps that pause playback, evaluate answers, show explanations, and resume smoothly.
- **Ask Questions** — Follow-up Q&A inside lessons (grounded in uploaded documents, general knowledge, or hybrid mode) plus voice input via local speech-to-text.
- **Assessment & Evaluation (`/assessment`)** — Configurable quizzes (question count and marks per question) with server-side grading, misconception detection, and adaptive recovery guidance.
- **Topic Mastery (`/mastery`)** — Concept-level mastery status and breakdown based on checkpoint and assessment performance.
- **Personalized Study Roadmap (`/roadmap`)** — Syllabus-grounded, day-wise study plans generated for either a Class & Subject or a Specific Topic based on the student's chosen duration and daily study hours.
- **Progress Tracking (`/progress`)** — Consolidated view of completed lessons, generated videos, study activity, and subject/concept performance.
- **Documents Library (`/documents`)** — Unified library listing uploaded study materials alongside automatically saved generated notes and video lessons (with MP4 download).

<div align="center">
  <img src="docs/assets/edumentor-demo.gif" alt="EduMentorAI animated teaching lesson demo showing multilingual visual explanations" width="680" />
</div>

---

## Technology Stack

| Category | Technologies Used |
|---|---|
| **Frontend** | Next.js `16.3.4` (App Router, Turbopack), React `19.2.8`, TypeScript `5`, Tailwind CSS `4`, `react-hook-form`, `zod`, `clsx`, `tailwind-merge`, `date-fns` |
| **Backend** | Python `3.10+` (`3.11-slim` in Docker), FastAPI `0.115.0`, Uvicorn `0.32.0`, Pydantic `2.9.2`, SQLAlchemy `2.0.34` (async), Alembic `1.13.2`, `httpx`, `structlog`, `tenacity` |
| **Database** | Neon PostgreSQL via `asyncpg`, `pgvector` (`Vector(1024)` embeddings), `aiosqlite` (for lightweight local tests) |
| **AI & LLM Providers** | NVIDIA API (`nvidia/nemotron-3.5-super-vl-120b-a12b` primary reasoning and lesson/script generation), Groq API (`qwen/qwen3.8-27b` supporting inference) |
| **Embeddings & RAG** | Jina AI Embeddings (`jina-embeddings-v5-text-small`, 1024 dimensions) and Jina Reranker (`jina-reranker-v3.5`), chunking, hybrid retrieval, and page-level source citations |
| **Text-to-Speech (TTS)** | Self-hosted local **Mithi v1 Edge** (`Apache-2.0`, 10 voices, 24 kHz WAV), `soundfile`, `safetensors`, `sentencepiece`, `misaki[en]`, `espeakng-loader`, CPU PyTorch `2.14.0` |
| **Speech-to-Text (STT)** | Self-hosted local **Whisper Small** via `faster-whisper` (INT8 quantization) |
| **OCR & Document Processing** | PyMuPDF (`pymupdf`), `pdfplumber`, `python-docx`, `python-pptx`, Tesseract OCR (`pytesseract`, `eng+hin`), OpenCV (`opencv-python-headless`), Pillow |
| **Video Generation & Rendering** | Pillow (with `Raqm` / HarfBuzz + `Noto Sans Devanagari` & `DejaVu Sans`), OpenCV, NumPy, SciPy, FFmpeg (`imageio-ffmpeg` / system `ffmpeg`, auto-detects `h264_nvenc` with `libx264` CPU fallback), WebVTT subtitles |
| **Infrastructure & Testing** | Docker & Docker Compose, GitHub Actions workflows (`.github/workflows/`), `pytest` / `pytest-asyncio` / `ruff` / `mypy` (backend), `vitest` / Testing Library / Playwright / ESLint (frontend) |

---

## System Architecture

```mermaid
flowchart TD
    User["Student Browser (Desktop / Tablet / Mobile)"] --> FE["Next.js 16 Frontend (:3000)"]
    FE -->|"REST JSON + Bearer JWT"| BE["FastAPI Backend (:8002 in Docker / :8000 local)"]

    subgraph Core["FastAPI Backend Services"]
        BE --> Auth["Auth, Profiles & Curriculum APIs"]
        BE --> Docs["Document Upload, Local OCR & RAG"]
        BE --> Notes["Structured Notes Generator"]
        BE --> Video["Background Video Job Runner"]
        BE --> Assess["Checkpoints, Assessments, Mastery & Roadmap"]
    end

    Docs --> Jina["Jina Embeddings v5 & Reranker v3.5"]
    Notes --> Nvidia["NVIDIA Nemotron 3.5 Super VL 120B"]
    Video --> Nvidia
    Video --> LocalAI["Local Mithi TTS • Animated 2D Teacher • Pillow Diagrams • FFmpeg"]
    Assess --> Nvidia

    Auth & Docs & Notes & Video & Assess --> DB[("Neon PostgreSQL + pgvector")]
    Docs & Video --> Store[("Local Storage (D:\\EduMentorAI or /app/storage)")]
```

### How Major Flows Work

- **Frontend & Backend Communication:** The Next.js frontend calls versioned FastAPI endpoints under `/api/v1/*` using `NEXT_PUBLIC_API_URL` and Bearer JWT tokens. Provider API keys remain strictly on the backend.
- **Database & Storage:** Relational data, curriculum/textbook metadata, lesson JSON, assessment attempts, and 1024-dim vector chunks are stored in Neon PostgreSQL (`pgvector`). Uploaded files, extracted artifacts, generated audio/diagrams/MP4/WebVTT files, and logs go through `StorageService` (`LocalStorageAdapter`).
- **AI Orchestration:** Centralized orchestration routes reasoning, lesson planning, script creation, and roadmap generation to NVIDIA Nemotron, supporting tasks to Groq, and embeddings/reranking to Jina AI, with timeouts, retry limits, and safe error classification.
- **Document Processing:** Uploaded PDFs, slides, DOCX, TXT, and images are validated, saved via `StorageService`, parsed with PyMuPDF (falling back to local Tesseract OCR for scanned PDFs/images), split into structured sections and overlapping chunks, embedded via Jina, and stored in `pgvector`.
- **Notes Generation:** `generate_lesson` builds profile- and language-aware prompts (English, Hindi, Marathi, or Hinglish), enforces Devanagari script presence for Indic selections (retrying once on truncation or language mismatch), persists the validated `StructuredLesson` in PostgreSQL, and surfaces it immediately in the Teaching Room and Documents Library.
- **Video Lesson Generation:** Runs asynchronously as a background job (`202 Accepted`) in parallel with Notes generation. Generates a concise script and milestone checkpoints, synthesizes narration with local Mithi TTS (using language-aware text normalization and voice validation), renders localized diagrams and animated 2D teacher frames, composes 16:9 H.264/AAC MP4 with FFmpeg, and saves a separate WebVTT subtitle track.
- **Assessment & Learning Progress:** Checkpoints and quizzes are graded server-side, feeding misconception analysis, adaptive recovery hints, concept mastery status, progress metrics, and study roadmap planning.

---

## Project Structure

```text
EduMentor-AI/
├── backend/
│   ├── alembic/              # Database schema migrations
│   ├── app/
│   │   ├── ai/               # Providers, orchestrator, RAG, OCR, TTS, STT, avatar, visuals & video
│   │   ├── api/v1/           # Versioned FastAPI route modules
│   │   ├── core/             # Configuration, security & structured logging
│   │   ├── db/               # SQLAlchemy models, connection & repositories
│   │   ├── schemas/          # Pydantic request/response contracts
│   │   └── services/         # StorageService abstraction, textbook registry & curriculum
│   ├── scripts/              # Seeding and utility scripts
│   ├── tests/                # Unit and integration test suites
│   └── Dockerfile            # Backend container image (includes FFmpeg, Tesseract & Noto Devanagari fonts)
├── frontend/
│   ├── src/
│   │   ├── app/              # Next.js App Router pages ((auth), (dashboard), onboarding)
│   │   ├── components/       # UI primitives, Teaching Room, Learn, Documents, Roadmap & layout
│   │   ├── lib/              # Typed API clients, auth/theme context & helpers
│   │   └── __tests__/        # Vitest component & integration tests
│   ├── e2e/                  # Playwright end-to-end tests
│   └── Dockerfile            # Frontend production container image
├── config/                   # YAML default settings and subject definitions
├── docs/
│   └── assets/               # Application preview screenshot and animated demo GIF
├── scripts/                  # Setup, model download, migration & health-check scripts
├── docker-compose.yml        # Default CPU Docker Compose stack
├── docker-compose.gpu.yml    # Optional GPU override file
├── .env.example              # Environment variable template (placeholders only)
└── README.md
```

---

## Installation and Setup

### Prerequisites

- **Docker Desktop** (recommended for containerized setup), **or**
- **Python 3.10+**, **Node.js 20+**, **FFmpeg**, and **Tesseract OCR** (`eng` + `hin`) for local execution.
- A **Neon PostgreSQL** database with the `pgvector` extension enabled.
- API keys for NVIDIA and Jina AI (Groq optional).
- Local model weights for **Mithi v1 Edge TTS** and **Whisper Small INT8 STT** placed in your `MODEL_CACHE_DIR` (see `scripts/download_models.py`).

### 1. Clone the Repository

```bash
git clone <your-repository-url>
cd EduMentor-AI
```

### 2. Configure Environment Files

Copy the templates and fill in your local values (never commit real secrets):

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```

- When running with **Docker Compose**, set `NEXT_PUBLIC_API_URL=http://localhost:8002` in `frontend/.env.local`.
- When running **locally without Docker**, set `NEXT_PUBLIC_API_URL=http://localhost:8000`.
- For Windows local storage/models, ensure directories exist (default `D:\EduMentorAI` and `D:\EduMentorAI\models`). In `docker-compose.yml`, set `MODEL_CACHE_HOST_DIR` and `STORAGE_HOST_DIR` in `.env` if you store them outside `./models` and `./storage`.

### 3. Option A — Start with Docker Compose (Recommended)

```bash
docker compose up -d --build
```

Stop containers (preserving volumes, images, and host storage):

```bash
docker compose down
```

### 4. Option B — Start Locally Without Docker

**Backend:**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend:**

```bash
cd frontend
npm ci
npm run dev
```

*(Optional)* Seed the textbook catalogue after migrations:

```bash
cd backend
python -m scripts.seed_textbooks
```

### 5. Access the Application & Health Check

| Service | Docker Compose | Local Dev |
|---|---|---|
| Frontend | `http://localhost:3000` | `http://localhost:3000` |
| Backend API Docs (Swagger) | `http://localhost:8002/docs` | `http://localhost:8000/docs` |
| Health Check | `http://localhost:8002/api/v1/health` | `http://localhost:8000/api/v1/health` |

---

## Environment Variables

Based on `.env.example` and `frontend/.env.example` (do not commit real credentials):

### Core & Database
| Variable | Purpose |
|---|---|
| `APP_NAME`, `APP_ENV`, `DEBUG` | Application identity, environment (`development`/`production`), and debug flag. |
| `API_HOST`, `API_PORT`, `FRONTEND_URL` | FastAPI bind address/port and allowed frontend origin. |
| `BACKEND_PORT`, `FRONTEND_PORT` | Optional host port overrides in `docker-compose.yml` (defaults: `8002` / `3000`). |
| `DATABASE_URL` | Neon PostgreSQL connection string (`postgresql+asyncpg://...`). |
| `JWT_SECRET`, `JWT_ALGORITHM` | Signing secret and algorithm (`HS256`) for auth tokens. |
| `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `RESET_TOKEN_EXPIRE_MINUTES` | Token expiration lifetimes. |
| `NEXT_PUBLIC_API_URL` | Backend base URL used by the Next.js frontend (`frontend/.env.local`). |

### AI, Embeddings & RAG
| Variable | Purpose |
|---|---|
| `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_MODEL` | Primary reasoning, lesson, script, and roadmap model (`nvidia/nemotron-3.5-super-vl-120b-a12b`). |
| `JINA_API_KEY`, `JINA_BASE_URL` | Authentication and endpoint for Jina embeddings and reranking. |
| `JINA_EMBEDDING_MODEL`, `JINA_EMBEDDING_DIM` | Embedding model (`jina-embeddings-v5-text-small`) and dimension (`1024`). |
| `JINA_RERANKER_MODEL`, `JINA_RERANKER_ENABLED`, `JINA_RERANKER_CANDIDATE_LIMIT` | Reranker configuration for document retrieval. |
| `GROQ_API_KEY`, `GROQ_MODEL` | Optional supporting inference provider (`qwen/qwen3.8-27b`). |
| `AI_REQUEST_TIMEOUT_SECONDS`, `AI_MAX_RETRIES`, `AI_MAX_DAILY_REQUESTS`, `AI_MAX_ESTIMATED_DAILY_COST_USD` | Timeout, retry, and daily budget guardrails. |
| `RAG_CHUNK_SIZE_TOKENS`, `RAG_CHUNK_OVERLAP_TOKENS`, `RAG_TOP_K`, `RAG_SIMILARITY_THRESHOLD` | Document chunking and retrieval tuning parameters. |

### Local Voice, OCR & Video
| Variable | Purpose |
|---|---|
| `TTS_PROVIDER`, `TTS_MODEL`, `TTS_DEVICE`, `TTS_THREADS`, `TTS_DEFAULT_VOICE`, `TTS_MAX_SEGMENT_CHARS` | Local Mithi v1 Edge TTS settings (`cpu` by default). |
| `STT_PROVIDER`, `STT_MODEL`, `STT_DEVICE`, `STT_COMPUTE_TYPE`, `STT_MAX_AUDIO_SECONDS`, `STT_MAX_UPLOAD_MB` | Local `faster-whisper` Small INT8 STT settings. |
| `MODEL_CACHE_DIR` | Directory containing local TTS/STT model weights (`/app/models` in Docker, `D:\EduMentorAI\models` on Windows). |
| `MODEL_CACHE_HOST_DIR`, `STORAGE_HOST_DIR` | Host paths mounted into Docker containers by `docker-compose.yml`. |
| `OCR_PROVIDER`, `OCR_ENGINE`, `LOCAL_OCR_ENABLED`, `OCR_LANGUAGES`, `OCR_MAX_PAGES`, `OCR_PAGE_TIMEOUT_SECONDS`, `OCR_MIN_CONFIDENCE`, `OCR_RENDER_DPI` | Local Tesseract OCR settings (`eng+hin`). |
| `VIDEO_WIDTH`, `VIDEO_HEIGHT`, `VIDEO_FPS`, `VIDEO_MAX_SEGMENT_SECONDS`, `AVATAR_DEFAULT_ID`, `FFMPEG_PATH` | Video resolution, frame rate, max part length, default avatar, and FFmpeg path. |

### Storage, Language & Optional Services
| Variable | Purpose |
|---|---|
| `STORAGE_BACKEND`, `LOCAL_STORAGE_ROOT`, `MAX_UPLOAD_SIZE_MB` | Centralized file storage backend (`local`), root directory, and upload size limit. |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_ENDPOINT` | Placeholders for future Cloudflare R2 storage (unused while `STORAGE_BACKEND=local`). |
| `DEFAULT_LANGUAGE`, `SUPPORTED_LANGUAGES` | Default and supported teaching languages (`en`, `hi`, `hinglish`, `mr`). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS`, `SMTP_USE_SSL` | Optional SMTP settings for password-reset email delivery. |
| `REDIS_URL` | Optional Redis URL for shared rate limiting across multiple workers. |

---

## Storage and Database

- **Neon PostgreSQL:** Primary relational store for users, student profiles, curriculum records, textbook metadata, uploaded document metadata, lessons, messages, media jobs, assessments, mastery state, and study roadmaps. Schema changes are managed with Alembic (`backend/alembic/`).
- **pgvector:** Used to store and similarity-search 1024-dimensional Jina embeddings for document chunks powering RAG retrieval and page-cited Q&A.
- **Local Storage:** All file operations go through `StorageService` (`LocalStorageAdapter`), rooted at `LOCAL_STORAGE_ROOT` (`D:\EduMentorAI` on Windows, mounted as `/app/storage` in Docker). Subdirectories organize `uploads/`, `generated/` (`audio`, `diagrams`, `videos`, `reports`), `processing/`, `avatars/`, `exports/`, `logs/`, and `backups/`.
- **Local Model Cache:** Self-hosted voice models live under `MODEL_CACHE_DIR` (`tts/mithi-v1-edge` and `stt/whisper-small`) and are mounted read-only into the backend container so images remain compact and offline-capable once downloaded.
- **Backups & Persistence:** Back up your Neon database branch regularly and snapshot `LOCAL_STORAGE_ROOT` separately, since uploaded files and generated MP4/WAV assets are stored on local disk rather than inside PostgreSQL.

---

## Supported Education

- **School Boards:** **CBSE**, **ICSE**, and **State Board** (with state selection).
- **Classes:** **Classes 1–12** with subject filtering.
- **Further & Other Paths:** **12th Completed**, **Engineering**, and **Other Educational Streams**.
- **Textbook Library Coverage:** Verified catalogue metadata currently covers **CBSE** (NCERT portal links), **ICSE** (official portal/publisher metadata), and **Maharashtra State Board** (Balbharati). Other state boards appear transparently as registry entries until their catalogues are integrated and verified.
- **Teaching Languages:** **English (`en`)**, **Hindi (`hi`)**, **Hinglish (`hinglish`)**, and **Marathi (`mr`)** — with local TTS defaults (`ahana` for Hindi, `charvi` for Hinglish and English, `vaidehi` for Marathi) and all 10 bundled Mithi voices verified across Hindi, Marathi, and English.

---

## Troubleshooting

- **Frontend cannot reach backend API:** Verify `NEXT_PUBLIC_API_URL` matches the running backend port (`http://localhost:8002` with Docker Compose vs `http://localhost:8000` when running `uvicorn` directly). Rebuild the frontend image after changing `NEXT_PUBLIC_*` build args.
- **Port already in use (`3000`, `8000`, `8002`):** Stop duplicate local servers or override `BACKEND_PORT` / `FRONTEND_PORT` in `.env` before running `docker compose up -d`.
- **Devanagari text appears as boxes (`□□□`) in generated videos:** Ensure the backend container was built with the current `backend/Dockerfile`, which installs `fontconfig` and `fonts-noto-core` (Noto Sans/Serif Devanagari) alongside `DejaVu Sans` for Latin/math/arrow glyphs and Pillow Raqm/HarfBuzz shaping.
- **`tts_local` or `stt_local` reports `NOT_CONFIGURED` in `/api/v1/health`:** Verify `MODEL_CACHE_DIR` (or `MODEL_CACHE_HOST_DIR` for Docker) points to the directory containing `tts/mithi-v1-edge` and `stt/whisper-small` downloaded via `scripts/download_models.py`.
- **`HTTP 400` on voice selection:** The API validates `(language, voice_id)` compatibility; omit `voice_id` to use the language's default or pick one returned by `GET /api/v1/teaching/tts/voices?language=<code>`.
- **Neon PostgreSQL SSL errors:** The backend normalizes `sslmode` / `channel_binding` query parameters for `asyncpg` automatically, including Neon `-pooler` endpoints. Confirm `DATABASE_URL` is valid and `pgvector` is enabled on the database.
- **First local video/audio request feels slow:** Local Mithi TTS and Whisper run on CPU inside the default Docker container; subsequent requests reuse the loaded model and cached WAV files.

---

## Security and Privacy

- **Secrets Management:** Never commit `.env`, `.env.local`, API keys, database credentials, or JWT secrets. `.gitignore` excludes environment files, logs, caches, and generated media artifacts.
- **Authentication & Ownership:** All student data, documents, lessons, media files, and assessments require valid JWT authentication and enforce per-user ownership checks on the backend.
- **Client Isolation:** External AI provider credentials and database URLs are never exposed to the browser or bundled into frontend assets.
- **Local-First Voice & OCR:** Speech synthesis, speech transcription, and OCR run locally with zero third-party audio or OCR cloud APIs.
- **Copyright Compliance:** Copyrighted textbooks (such as NCERT PDFs) are linked to their official portals instead of being rehosted or redistributed.
- **Credential Rotation:** If deploying publicly or sharing a fork, rotate all development API keys, `JWT_SECRET`, and database credentials beforehand.

---

## License

No formal open-source license has been established for this repository yet (the root `LICENSE` file is currently empty/placeholder). Contact the repository owner before reusing, redistributing, or publishing under commercial or open-source terms.
