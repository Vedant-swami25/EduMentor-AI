# EduMentorAI — Phase 2 Implementation Plan

**Phase:** Phase 2 — AI Teaching Engine, Document Intelligence, RAG & AI Orchestration  
**Architecture Decision:** Custom modular Python orchestrator (`backend/app/ai/`) — no LangChain/LangGraph/CrewAI overhead.

---

## Step-by-Step Sequence

### 1. Configuration & Cost-Control Foundation
- Update `backend/app/core/config.py`, root `.env.example`, and `backend/.env.example` with centralized Phase 2 settings:
  - `NVIDIA_API_KEY`, `NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1`, `NVIDIA_MODEL=nvidia/nemotron-3-ultra-550b-a55b` (also alias-compatible with `NVIDIA_API_MODEL`).
  - `MISTRAL_API_KEY`, `MISTRAL_OCR_MODEL=mistral-ocr-4-1`, `MISTRAL_EMBEDDING_MODEL=mistral-embed`, `MISTRAL_EMBEDDING_DIM=1024`, `MISTRAL_CHAT_MODEL=mistral-small-latest`, `MISTRAL_OCR_ENABLED=false`.
  - `GROQ_API_KEY`, `GROQ_MODEL=llama-3.3-70b-versatile`.
  - Timeouts, retries, chunk size/overlap, top-k, similarity threshold, usage budgets (`AI_MAX_DAILY_REQUESTS`, `AI_MAX_OCR_PAGES_PER_DOC`, `AI_MAX_ESTIMATED_DAILY_COST_USD`).

### 2. Database Schema & Non-Destructive Migration `006_phase2_teaching_rag.py`
Add portable SQLAlchemy models (`backend/app/db/models/teaching.py`) referencing `users` and `stored_files` (no binary blobs, no `D:\` paths, `1024`-dim `pgvector` on Postgres / JSON list on SQLite for offline tests):
- `teaching_documents` (links `user_id`, `stored_file_id`, `title`, `page_count`, `status`: `uploaded|queued|processing|ocr_required|embedding|ready|failed`, `ocr_required`, `ocr_used`, `error_message`, `structure_json`, `content_hash`)
- `teaching_document_pages` (page_number, extracted_text, extraction_method, needs_ocr, tables_json, figure_refs_json)
- `teaching_document_sections` (parent_id, title, level, section_type, start_page, end_page, uncertain, order_idx)
- `teaching_document_chunks` (section_id, page_number, chunk_index, content, content_hash, token_count, metadata_json, embedding `Vector(1024)` / JSON variant) — unique `(document_id, chunk_index)` prevents duplicates on reprocess!
- `teaching_lessons` (user_id, topic, document_id, section_id, mode, language, answer_source, lesson_json, providers_used_json, grounded, created_at)
- `ai_usage_logs` (user_id, provider, model, task_type, input_tokens, output_tokens, ocr_pages, embedding_tokens, request_count, estimated_cost_usd, status, created_at)

### 3. Backend AI Architecture (`backend/app/ai/`)
- **Providers (`providers/`):** `base_provider.py`, `nvidia_provider.py`, `mistral_provider.py`, `groq_provider.py` — async `httpx`, timeouts, exponential backoff retries, HTTP 429 rate-limit handling, zero secret logging, strict missing-key guard.
- **Orchestrator (`orchestrator/`):** `provider_registry.py`, `usage_tracker.py` (DB + configurable budget guard), `task_classifier.py`, `router.py`, `context_builder.py`, `response_validator.py`, `workflow_manager.py`, `orchestrator.py`.
- **Documents (`documents/`):** `document_parser.py` (PDF via PyMuPDF+pdfplumber, DOCX, PPT/PPTX, TXT, image inspection), `document_classifier.py` (text vs scanned/OCR-needed), `document_structure.py` (chapters/sections/definitions/examples/formulas/exercises with `uncertain` flag), `document_chunker.py` (structural/semantic, formula & table preserving, dedup hashing), `document_processor.py` (stores extracted text & artifacts in `D:\EduMentorAI\processing\`, honest `ocr_required` when disabled), `document_service.py` (coordinates `FileService`, duplicate hash detection, status, reprocess, delete).
- **RAG (`rag/`):** `embedding_service.py` (Mistral `mistral-embed`, 1024-dim, batching + budget check), `vector_store.py` (Neon `pgvector` cosine distance `<=>` + exact cosine similarity fallback for SQLite tests, strict `user_id` ownership isolation), `reranker.py`, `citation_service.py`, `retrieval_service.py` (doc-specific & multi-doc retrieval, similarity threshold, dedup, 3 answer modes: `document_only` / `general_knowledge` / `hybrid`).
- **Teaching (`teaching/`):** `teaching_context.py`, `lesson_planner.py`, `lesson_generator.py` (strict Pydantic 12-section lesson schema, 3 modes: `basic_overview` / `for_exam` / `topic_mastery`, languages: `en` / `hi` / `hinglish`).

### 4. Authenticated Phase 2 API Endpoints (`backend/app/api/v1/teaching.py`)
- `/api/v1/teaching/documents` — upload, list (paginated), details, delete, structure, retry processing
- `/api/v1/teaching/processing/{document_id}` — processing status & stage summary
- `/api/v1/teaching/topics/lesson` & `/api/v1/teaching/lessons` & `/api/v1/teaching/lessons/{lesson_id}` — generate/list/retrieve structured lessons
- `/api/v1/teaching/questions` — document-grounded / general / hybrid Q&A with citations
- `/api/v1/teaching/providers/status` & `/api/v1/teaching/usage/summary` — honest provider configuration & usage summary

### 5. Frontend Teaching Room UI (`frontend/src/app/(dashboard)/teaching-room/page.tsx`)
- Option A: **Upload Document** — upload (PDF/PPT/PPTX/DOCX/TXT/JPG/JPEG/PNG), progress, honest status badge (`Uploaded`, `Queued`, `Processing`, `OCR Required`, `Embedding`, `Ready`, `Failed`), extracted chapter/topic viewer, Learn from Document, Document Q&A with 3 answer-source modes & citations, delete/retry.
- Option B: **Learn a Topic** — topic input, 3 learning modes (`Basic Overview`, `For Exam` with optional exam detail, `Topic Mastery`), language selector (`English`, `Hindi`, `Hinglish`), full 12-section structured lesson renderer.
- Reuse existing Tailwind v4 design system and Light/Dark/System theme.

### 6. Automated Testing & Documentation
- Unit & integration tests (mocked providers, zero paid API calls): document parsing (PDF/DOCX/PPTX/TXT/scanned OCR), chunking/dedup, RAG & citations & ownership isolation, orchestrator routing/retries/timeout/budget limits, 3 learning modes & 3 languages, security (unauthorized/cross-student/traversal/unsafe files).
- Frontend Vitest tests, `tsc --noEmit`, `eslint`, `next build`.
- Documentation deliverables: `PHASE_2_AUDIT.md`, `PHASE_2_IMPLEMENTATION_PLAN.md`, `AI_ORCHESTRATOR_ARCHITECTURE.md`, `RAG_PIPELINE.md`, `DOCUMENT_PROCESSING.md`, `PROVIDER_CONFIGURATION.md`, `PHASE_2_COMPLETION_REPORT.md`.
