# EduMentorAI — Final System Architecture (Phases 1–5)

```text
Student (Browser / Mobile)
  ↓
Next.js 16 + React 19 + TypeScript + Tailwind v4 Frontend
  ↓  (JWT Bearer Auth; zero secrets or DB URLs in browser)
FastAPI Backend (/api/v1)
  ├── Auth, Onboarding & Curriculum (Phase 1)
  ├── FileService -> StorageService -> LocalStorageAdapter (D:\EduMentorAI\)
  ├── Centralized AI Orchestrator (Phase 2)
  │     ├── NVIDIA Nemotron 3 Ultra 550B A55B — Primary Reasoning Brain (LOCKED)
  │     ├── Mistral — Document OCR 4.1 (opt-in), mistral-embed (1024-d), Chat
  │     ├── Groq — Fast Supporting Specialist
  │     └── Google Gemini — TTS (gemini-3.8-flash-tts / lite fallback, Free-Tier Guard)
  ├── Local Media Engine (Phase 3)
  │     ├── Lightweight 2D Rigged Avatar (CPU, 0 MB VRAM) + Viseme Lip-Sync
  │     ├── Subject-Aware Visual Generator (English + Hindi Devanagari)
  │     └── FFmpeg 7.1 16:9 H.264/AAC Composer + WebVTT Captions
  ├── Interactive Learning & Assessment (Phase 4)
  │     ├── Checkpoints, Tiered Answer Evaluation, Misconception Detection
  │     ├── Adaptive Recovery (7 non-repeating strategies, max 3 attempts)
  │     └── Unlock-Enforced, Server-Scored, Idempotent Assessments
  └── Learning Intelligence Engine (Phase 5)
        ├── Curriculum Concept Graph (BFS upstream + Kahn topological order)
        ├── Unified Multi-Signal Learning State (6 explicit statuses)
        ├── Priority Engine + 4-Scenario Time Management
        └── Personalized Learning Roadmap (live Dashboard integration)
  ↓
Neon PostgreSQL 18.7 + pgvector 0.8.7 (Alembic head: 009_phase5_intel)
```

## Storage Separation
- **Relational + Vector Data:** Neon PostgreSQL (`teaching_document_chunks.embedding` is `Vector(1024)` with HNSW cosine index).
- **Binary Files & Media:** Centralized `D:\EduMentorAI\` directory (`uploads/`, `generated/`, `processing/`, `avatars/`, `exports/`, `logs/`, `backups/`). Database records store **relative POSIX `storage_key`s only**, keeping future migration to Cloudflare R2 / Backblaze B2 / S3 a single adapter swap.

## Alembic Migration Chain
`001_initial_schema` → `002_seed_data` → `003_documents_and_rag` → `004_phase1_foundation` → `005_stored_files` → `006_phase2_teaching_rag` → `007_phase3_media_pipeline` → `008_phase4_assessment` → `009_phase5_intel`
