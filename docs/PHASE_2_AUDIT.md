# EduMentorAI — Phase 2 Repository Audit

**Audit Date:** 2026-12-28  
**Scope:** Pre-implementation audit for Phase 2 (AI Teaching Engine, Document Intelligence, RAG & AI Orchestration)

---

## 1. Existing Phase 1 Foundation (Reusable)

- **Auth & Security:** `app/core/security.py`, `app/api/v1/deps.py` (`get_current_user`), DB-backed `refresh_tokens` and `password_reset_tokens`.
- **Student Profiles & Curriculum:** `StudentProfileRepository` (class, board, state, enrolled/strong/weak subjects, preferences), `CurriculumService` (Single Source of Truth, always `ICSE` never `CISCE`).
- **Event History:** `LearningEventRepository` (`learning_events` table).
- **Centralized Local Storage (`D:\EduMentorAI`):** `StorageService`, `LocalStorageAdapter`, `FileService`, `stored_files` metadata table, relative POSIX storage keys, atomic writes via `D:\EduMentorAI\processing\temporary_files`, executable blocklist, traversal guards.
- **Neon PostgreSQL Driver Layer:** `app/db/connection.py` with `prepare_asyncpg_connection()` (pooled `-pooler` disables statement cache; direct `DATABASE_URL_UNPOOLED` for Alembic; verified TLS).
- **Frontend Shell:** Next.js 16.3.4, React 19, Tailwind v4, Light/Dark/System theme (`ThemeProvider` + anti-FOUC script), exact 7-item `Sidebar`, functional `Dashboard` & `Learn`, placeholder `Teaching Room`.

## 2. Installed Document Parsing & Runtime Packages

| Package | Version | Phase 2 Role |
|---|---|---|
| `PyMuPDF` (`fitz` module) | `1.23.26` | Local PDF text extraction & scanned-page detection |
| `pdfplumber` | `0.11.4` | PDF table/layout extraction fallback |
| `python-pptx` | `1.0.2` | PPTX slide text & table extraction |
| `python-docx` | `1.1.2` | DOCX paragraph & table extraction |
| `Pillow` | `11.1.0` | Image inspection for JPG/JPEG/PNG |
| `httpx` | `0.28.1` | Async HTTP client for NVIDIA, Mistral, and Groq REST APIs |
| `pgvector` | `0.2.5` | PostgreSQL `Vector(1024)` column support |
| `aiofiles` | `25.1.0` | Async local disk I/O |

*(No LangChain, LangGraph, or CrewAI installed or needed — custom Python orchestrator is lighter, explicit, and avoids lock-in.)*

## 3. Existing Phase 2 Scaffolding & Critical Issues Found

| File / Area | Issue Found | Phase 2 Resolution |
|---|---|---|
| `app/db/models/document.py` | Uses `Vector(1536)` (OpenAI default!) and duplicates `ix_documents_user_id` (`index=True` + `__table_args__`) | Introduce clean Phase 2 migration `006_phase2_teaching_rag.py` with `1024`-dim `mistral-embed` vectors, `teaching_documents`, `teaching_document_pages`, `teaching_document_sections`, `teaching_document_chunks`, `teaching_lessons`, `ai_usage_logs` — preserving existing `documents` tables untouched! |
| `app/alembic/versions/003_documents_and_rag.py` | Broken `postgresql.VECTOR(1536)` attribute error | Keep untouched for history; document requirement to fix before fresh PostgreSQL `003` run. New `006` uses `pgvector.sqlalchemy.Vector(1024)` properly. |
| `app/services/document_processing/service.py` | **Fakes OCR** (`page.ocr_applied = True` without calling OCR!), imports `datetime` at bottom, ignores `user_id` | Build honest, cost-protected `backend/app/ai/documents/` pipeline: local extraction first, `MISTRAL_OCR_ENABLED=false` safe default, explicit `ocr_required` status when OCR is disabled or unconfigured! |
| `app/services/ai_orchestrator/` | Unmounted legacy code, mixed OpenAI embedding refs, no usage/budget tracking, no retries/backoff, no structured lesson validator | Build clean `backend/app/ai/` architecture with `orchestrator/`, `providers/`, `teaching/`, `documents/`, `rag/` matching the exact spec! |
| `frontend/src/app/(dashboard)/teaching-room/page.tsx` | Phase 1 placeholder | Upgrade to full Phase 2 Teaching Room UI (Option A: Upload Document + Option B: Learn a Topic, 3 modes, English/Hindi/Hinglish, real statuses, citations). |

## 4. Official Model Catalogue Verification (2026-12-28)

| Role | Provider | Exact Model ID | Verification |
|---|---|---|---|
| **Primary Reasoning Brain** | NVIDIA | `nvidia/nemotron-3-ultra-550b-a55b` (`https://integrate.api.nvidia.com/v1`) | Locked by project owner |
| **OCR Specialist** | Mistral | `mistral-ocr-4-1` (`MISTRAL_OCR_ENABLED=false` default) | Locked by project owner; docs confirm OCR 4.1 |
| **Embedding Specialist** | Mistral | `mistral-embed` (dimension `1024`) | Verified via `docs.mistral.ai` |
| **General Chat Specialist** | Mistral | `mistral-small-latest` (configurable via `MISTRAL_CHAT_MODEL`) | Verified via `docs.mistral.ai` (Mistral Small 4) |
| **Fast Supporting Specialist** | Groq | `llama-3.3-70b-versatile` (configurable via `GROQ_MODEL`) | Verified via `console.groq.com` production models |

## 5. Missing Local Credentials (Honest Status)

- `NVIDIA_API_KEY`: **NOT_CONFIGURED**
- `MISTRAL_API_KEY`: **NOT_CONFIGURED**
- `GROQ_API_KEY`: **NOT_CONFIGURED**
- `DATABASE_URL` (Neon): **NOT_CONFIGURED** (`neon` CLI unauthenticated)
- `GEMINI_API_KEY`: Not required in Phase 2

Automated tests will use **mocked providers** and async SQLite (with cosine-similarity fallback in `vector_store.py` matching pgvector cosine ordering!). Zero paid API calls will be made. Live Neon pgvector & live provider smoke tests will be reported as **NOT RUN / BLOCKED BY MISSING CREDENTIALS**.
