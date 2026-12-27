# EduMentorAI — RAG Pipeline (Phase 2)

## 1. End-to-End Retrieval-Augmented Generation Flow

```text
Student Question (or Document-Grounded Lesson Request)
  ↓
TaskClassifier (document_only / hybrid / general_knowledge)
  ↓
EmbeddingService (Mistral mistral-embed, 1024-dim)
  ↓
VectorStore Search
  ├─ PostgreSQL (Neon): pgvector cosine distance (<=>) with HNSW index
  └─ SQLite (offline tests): deterministic Python cosine similarity
  ↓  [STRICT FILTER: user_id = current_user.id, optional document_ids, threshold, dedup]
Lightweight Reranker (80% cosine similarity + 20% query-term overlap)
  ↓
CitationService ([Source N] blocks with document title, page number, section, excerpt)
  ↓
ContextBuilder (Student profile + board/class/subjects/language + RAG excerpts)
  ↓
Nemotron 3 Ultra 550B A55B Reasoning
  ↓
ResponseValidator + UsageTracker + LearningEvent
  ↓
Grounded Answer with Explicit Source References
```

## 2. Embedding Specification

- **Provider:** Mistral (`MISTRAL_API_KEY`)
- **Model ID:** `mistral-embed` (configured via `MISTRAL_EMBEDDING_MODEL`)
- **Vector Dimension:** **1024** (`MISTRAL_EMBEDDING_DIM=1024`)
- **Batching:** `MistralProvider.embed_texts(texts, batch_size=32)` with retry/backoff.
- **Dimension guard:** Every returned vector is checked for `len(vec) == 1024`; mismatches raise `ValueError` instead of silently corrupting pgvector storage.
- **Graceful unconfigured state:** When `MISTRAL_API_KEY` is missing, documents still extract, structure-detect, and chunk cleanly (`status = "ready"`), with an explicit warning message noting embeddings were skipped.

## 3. Database Storage (Neon PostgreSQL + pgvector)

Migration: `backend/alembic/versions/006_phase2_teaching_rag.py`

- Enables `CREATE EXTENSION IF NOT EXISTS vector`.
- Table `teaching_document_chunks`:
  - `document_id`, `user_id`, `section_id`, `page_number`, `chunk_index`
  - `content`, `content_hash` (SHA-256 for deduplication), `token_count`
  - `metadata_json` (`page_number`, `section_title`, `section_type`, `figure_refs`, `has_table`)
  - `embedding`: `Vector(1024)` on PostgreSQL / `JSON` float list on SQLite
  - `embedding_model`: records exact model used (`mistral-embed`)
  - Unique constraints: `(document_id, chunk_index)` and `(document_id, content_hash)`
  - HNSW index on `embedding` (`vector_cosine_ops`) on PostgreSQL.

> Physical binary files are **never** stored in PostgreSQL; they live under `D:\EduMentorAI\` and are referenced only via relative `storage_key`s in `stored_files`.

## 4. Retrieval Guarantees & Source Modes

Every query supports three explicit student-selected modes:

1. **`document_only` (Uploaded Material Only):**
   - Strictly grounded in retrieved chunks belonging to the student.
   - If zero chunks pass `RAG_SIMILARITY_THRESHOLD` (default `0.25`), the orchestrator honestly reports that the uploaded material does not contain enough relevant information instead of fabricating an answer.
2. **`general_knowledge`:**
   - Skips RAG retrieval and answers using Nemotron tailored to the student's profile.
   - Prompt explicitly forbids pretending statements came from an uploaded document.
3. **`hybrid` (Combine Both):**
   - Retrieves relevant chunks and instructs Nemotron to cite document passages as `[Source N]` while clearly distinguishing general subject knowledge.

## 5. Security & Ownership Isolation

- Both `teaching_document_chunks.user_id` **and** `teaching_documents.user_id` are filtered inside every SQL query (`VectorStore._search_pgvector` and `_search_python_cosine`).
- Passing another student's `document_id` in `document_ids` returns **0 chunks** (`grounded: false`).
- Duplicate chunks within a query result are deduplicated by `content_hash`.

## 6. Configurable Parameters (`backend/app/core/config.py`)

| Variable | Default | Purpose |
|---|---|---|
| `RAG_CHUNK_SIZE_TOKENS` | `450` | Target chunk size |
| `RAG_CHUNK_OVERLAP_TOKENS` | `75` | Trailing paragraph overlap budget |
| `RAG_TOP_K` | `6` | Maximum chunks returned to Nemotron |
| `RAG_SIMILARITY_THRESHOLD` | `0.25` | Minimum cosine similarity required to count as grounded |
| `MISTRAL_EMBEDDING_MODEL` | `mistral-embed` | Embedding model ID |
| `MISTRAL_EMBEDDING_DIM` | `1024` | Vector column dimension |
