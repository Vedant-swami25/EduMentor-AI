# EduMentorAI — AI Orchestrator Architecture (Phase 2)

## 1. Design Decision: Custom Python Orchestrator

EduMentorAI uses a **clean, explicit, code-based Python orchestrator** inside the FastAPI backend (`backend/app/ai/orchestrator/`). External agent frameworks (LangChain, LangGraph, CrewAI) were intentionally omitted in Phase 2 because:

- Phase 2 workflows are deterministic pipelines (classify → optional RAG → Nemotron synthesis → Pydantic validation → usage logging).
- Avoiding heavy abstraction layers prevents provider lock-in, simplifies error handling and retry backoff, and keeps unit/integration tests fast and transparent.
- Provider integrations remain cleanly isolated behind `BaseAIProvider` so future stateful multi-step workflows (Phases 4–5) can introduce a graph engine later only if genuinely needed.

## 2. Locked Provider Role Matrix

| Role | Provider | Exact Model ID | Base URL | Responsibilities |
|---|---|---|---|---|
| **Primary Reasoning Brain (LOCKED)** | NVIDIA Integrate | `nvidia/nemotron-3-ultra-550b-a55b` | `https://integrate.api.nvidia.com/v1` | Lesson planning, personalized 12-section teaching, grounded & hybrid Q&A, complex reasoning, final synthesis |
| **Document & RAG Specialist** | Mistral | `mistral-ocr-4-1` (OCR)<br>`mistral-embed` (1024-dim)<br>`mistral-small-latest` (Chat) | `https://api.mistral.ai/v1` | Scanned PDF/image OCR (only when `MISTRAL_OCR_ENABLED=true`), batch embeddings for pgvector, document structure assistance |
| **Fast Supporting Specialist** | Groq | `llama-3.3-70b-versatile` | `https://api.groq.com/openai/v1` | Lightweight intent classification, short auxiliary transformations, query rewrites |
| **Phase 3 Only (Not Used Here)** | Google Gemini | `gemini-1.5-pro` (reserved) | — | Reserved for Phase 3 TTS & multimodal generation; not called or required in Phase 2 |

> The coding agent's runtime model never changes EduMentorAI's configured runtime models. All model IDs are centralized in `backend/app/core/config.py`.

## 3. Module Layout

```text
backend/app/ai/
├── orchestrator/
│   ├── orchestrator.py        # EduMentorOrchestrator entry point
│   ├── router.py              # Explicit TaskType -> RoutingDecision table
│   ├── task_classifier.py     # Deterministic question & intent classification
│   ├── workflow_manager.py    # Structured WorkflowResult envelope
│   ├── context_builder.py     # Combines StudentProfile + optional RAG context
│   ├── response_validator.py  # Validates StructuredLesson & non-empty answers
│   ├── provider_registry.py   # Instantiates providers & reports READY / NOT_CONFIGURED
│   └── usage_tracker.py       # DB-backed usage ledger & pre-flight budget guard
├── providers/
│   ├── base_provider.py       # BaseAIProvider, typed errors, retry/backoff, JSON parser
│   ├── nvidia_provider.py     # Locked Nemotron 3 Ultra 550B A55B adapter
│   ├── mistral_provider.py    # OCR 4.1, 1024-d mistral-embed, mistral-small-latest
│   └── groq_provider.py       # llama-3.3-70b-versatile adapter
├── teaching/
│   ├── teaching_context.py    # Board (ICSE/CBSE/State Board), class, subjects, language
│   ├── lesson_planner.py      # Pydantic StructuredLesson (12 sections) & prompts
│   └── lesson_generator.py    # Budget check -> Nemotron JSON mode -> validation
├── documents/
│   ├── document_parser.py     # Local-first PDF/DOCX/PPTX/TXT/image inspection
│   ├── document_classifier.py # Detects scanned / low-text pages requiring OCR
│   ├── document_structure.py  # Chapters, sections, topics, definitions, examples, formulas
│   ├── document_chunker.py    # Boundary-aware semantic chunking + SHA-256 dedup
│   ├── document_processor.py  # 6-stage pipeline reading D:\EduMentorAI via StorageService
│   └── document_service.py    # Owner-isolated upload, duplicate check, retry & delete
└── rag/
    ├── embedding_service.py   # Batched mistral-embed with UsageTracker integration
    ├── vector_store.py        # Dual-mode Neon pgvector (<=>) & SQLite cosine fallback
    ├── reranker.py            # Zero-cost lexical + vector blend (80% cosine / 20% overlap)
    ├── citation_service.py    # [Source N] context builder with page numbers & excerpts
    └── retrieval_service.py   # Owner-scoped semantic search & event recording
```

## 4. Routing Policy (`router.py`)

| `TaskType` | Primary Provider | RAG? | Rationale |
|---|---|---|---|
| `LESSON_GENERATION` | `nvidia` | Optional (when `document_id` + `document_only`/`hybrid`) | Nemotron owns lesson planning and synthesis |
| `DOCUMENT_QA` | `nvidia` | Yes (`mistral_embed` + vector store) | Retrieve student-owned chunks; reason strictly from sources |
| `HYBRID_QA` | `nvidia` | Yes | Combine document citations with general knowledge, labeled distinctly |
| `GENERAL_QA` | `nvidia` | No | Direct Nemotron reasoning tailored to student profile |
| `DOCUMENT_OCR` | `mistral` | No | `mistral-ocr-4-1` only when `MISTRAL_OCR_ENABLED=true` and within budget |
| `DOCUMENT_EMBEDDING` | `mistral` | No | `mistral-embed` (1024-dim) |
| `DOCUMENT_STRUCTURE` | `mistral` | No | Mistral specialist when requested |
| `FAST_CLASSIFICATION` | `groq` | No | Fast lightweight classification (`llama-3.3-70b-versatile`) |
| `QUERY_REWRITE` | `groq` | No | Short auxiliary query rewrites |

## 5. Reliability & Error Handling

- **Missing credentials:** Every provider checks `is_configured` first and raises `ProviderNotConfiguredError` without issuing any outbound HTTP call.
- **Retry with exponential backoff (`execute_with_retry`):**
  - `HTTP 429`: honors `Retry-After` header (capped at 10s), retries up to `AI_MAX_RETRIES`, then raises `ProviderRateLimitError`.
  - `HTTP 5xx` & network errors: exponential backoff (`base_delay * 2**attempt`, capped at 8s).
  - Timeouts: retries up to `AI_MAX_RETRIES`, then raises `ProviderTimeoutError`.
  - Other `HTTP 4xx`: fails immediately without retrying and never logs request bodies or secrets.
- **Cost & budget enforcement (`UsageTracker`):** Checks `AI_MAX_DAILY_REQUESTS`, `AI_MAX_ESTIMATED_DAILY_COST_USD`, and `AI_MAX_OCR_PAGES_PER_DOC` before every provider call. Raises `UsageBudgetExceededError` cleanly when reached.
- **Structured JSON recovery:** `extract_json_object` handles Markdown code fences and parses directly into `StructuredLesson` Pydantic schema.

## 6. Learning History Events

`LearningEventRepository` records Phase 2 events in `learning_events` (Neon PostgreSQL):
`document_uploaded`, `document_processed`, `document_ocr_required`, `document_failed`, `lesson_requested`, `lesson_generated`, `lesson_completed`, `question_asked`, `rag_retrieval_performed`.
