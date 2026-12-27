# EduMentorAI — Document Processing Pipeline (Phase 2)

## 1. Storage Foundation

All uploaded and derived document artifacts use the existing Phase 1 `StorageService` / `LocalStorageAdapter` rooted at **`D:\EduMentorAI\`** (`STORAGE_BACKEND=local`, `LOCAL_STORAGE_ROOT=D:\EduMentorAI`).

- Uploaded binaries: `D:\EduMentorAI\uploads\documents\{pdf,ppt,docx,txt}\` and `D:\EduMentorAI\uploads\images\`
- Normalized extracted JSON artifacts: `D:\EduMentorAI\processing\extracted_text\`
- Temporary files: `D:\EduMentorAI\processing\temporary_files\` (cleaned after processing)
- Database records store **only relative POSIX `storage_key`s**, never absolute `D:\` paths and never binary blobs.
- No files are written to `C:\` or `frontend/public/`.

## 2. Supported Formats & Local-First Extraction

| Format | Extensions / MIME | Local Extractor | Notes |
|---|---|---|---|
| PDF (text-based) | `.pdf` / `application/pdf` | `PyMuPDF` (`fitz`) + `pdfplumber` tables | Extracts text, table rows, and image references per page |
| PDF (scanned) | `.pdf` | `DocumentClassifier` (< 40 chars/page) | Routed to Mistral OCR 4.1 **only if** `MISTRAL_OCR_ENABLED=true` |
| Word | `.docx` | `python-docx` | Preserves headings (`#`, `##`, `###`) and tables |
| PowerPoint | `.pptx` | `python-pptx` | One `ExtractedPage` per slide, including slide tables |
| Legacy PPT | `.ppt` | Rejected cleanly | Explains conversion to `.pptx`/`.pdf` is required without LibreOffice |
| Plain Text | `.txt` | UTF-8 with `latin-1` fallback | Direct decode |
| Images | `.jpg`, `.jpeg`, `.png` | `Pillow` dimension inspection | Always flagged as requiring OCR |

Unsafe extensions (e.g. `.exe`), MIME mismatches, path traversal attempts, and files exceeding `MAX_UPLOAD_SIZE_MB` (default `50 MB`) are rejected by `FileService`.

## 3. Six-Stage Pipeline (`DocumentProcessor.process`)

1. **Read from Storage:** Stream raw bytes from `D:\EduMentorAI` via `StorageService.get_file(storage_key)`.
2. **Local Extraction First:** Dispatch `parse_document_locally()` before considering any paid OCR API.
3. **Scanned-Page Classification & Cost-Guarded OCR:**
   - `DocumentClassifier` flags any image or page with `< 40` extracted characters.
   - If OCR is required:
     - `MISTRAL_OCR_ENABLED=false` (default) → stops honestly at `status = "ocr_required"` with message explaining how to enable OCR.
     - Missing `MISTRAL_API_KEY` → stops honestly at `status = "ocr_required"`.
     - Exceeds `AI_MAX_OCR_PAGES_PER_DOC` (default `50`) or daily budget → stops honestly at `status = "ocr_required"`.
     - Enabled + configured + within budget → calls `mistral-ocr-4-1`, records `ocr_pages` in `ai_usage_logs`, replaces scanned pages with OCR markdown/tables/figure references.
4. **Normalization & Artifact Persistence:** Writes normalized JSON (`document_id`, `pages`, `method`, `text`, `tables`, `figure_refs`) to `D:\EduMentorAI\processing\extracted_text\`.
5. **Structure Detection (`detect_document_structure`):**
   - Detects chapters, sections, topics, subtopics, definitions, examples, formulas, and exercises.
   - Heuristic detections (numbered lines, `=` formula lines) are explicitly marked `uncertain = true`.
   - Never invents missing content.
6. **Semantic Chunking & Embeddings:**
   - `chunk_document()` splits along paragraph and section boundaries, keeps `[Table]` units intact, carries overlap tokens, preserves `page_number` and `section_title`, and deduplicates using SHA-256 `content_hash`.
   - Calls `EmbeddingService` (`mistral-embed`, 1024-dim) when `MISTRAL_API_KEY` is set.
   - Cleans temporary processing artifacts and sets `status = "ready"`.

## 4. Document Status Lifecycle

- `uploaded` → file accepted
- `queued` → metadata created in database
- `processing` → local extraction / OCR / structure detection running
- `ocr_required` → scanned/image content detected while OCR is disabled, unconfigured, or over budget
- `embedding` → generating 1024-dim `mistral-embed` vectors
- `ready` → chunks stored and ready for Q&A / lessons (may include warning if embeddings were skipped due to missing `MISTRAL_API_KEY`)
- `failed` → processing error with actionable `error_message`

## 5. Deduplication & Reprocessing

- **Upload deduplication:** SHA-256 hash of file bytes is checked per `user_id`. Re-uploading an identical file returns the existing `TeachingDocument` with `is_duplicate = true` instead of duplicating files or vectors.
- **Safe retry/reprocess:** `POST /api/v1/teaching/documents/{document_id}/retry` clears derived `pages`, `sections`, and `chunks` before regenerating them — preventing duplicate vectors while keeping the original `D:\EduMentorAI` binary untouched.
- **Delete:** Deletes DB record, extracted JSON artifact, and physical file on `D:\EduMentorAI`.
