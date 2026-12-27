# EduMentorAI — Media Storage Architecture (Phase 3)

## 1. Centralized Local Storage (`D:\EduMentorAI\`)

All Phase 3 generated media uses the existing Phase 1 `StorageService` / `LocalStorageAdapter`. Zero media binaries are stored in Neon PostgreSQL or `frontend/public/`.

```text
D:\EduMentorAI\
├── generated\
│   ├── audio\       # Cached & synthesized WAV narration per user
│   ├── diagrams\    # Pre-rendered educational diagram PNGs
│   ├── images\      # MP4 video thumbnails (PNG)
│   └── videos\      # 16:9 H.264/AAC MP4 parts + synchronized WebVTT (.vtt)
├── avatars\
│   └── models\      # Reserved for future exported avatar assets
└── processing\
    └── temporary_files\job_<id>\   # Ephemeral FFmpeg/WAV workspace (auto-cleaned)
```

## 2. Database Records (Relative Storage Keys Only)

No absolute `D:\` paths are stored in database columns:
- `audio_assets.storage_key`
- `lesson_segments.diagram_storage_key`
- `video_assets.video_storage_key`, `caption_storage_key`, `thumbnail_storage_key`
- `avatar_configurations.asset_storage_key`

This keeps cloud migration to Cloudflare R2 / Backblaze B2 / S3 purely a `StorageService` adapter swap.

## 3. Security & Streaming

- Every media endpoint requires authentication (`401` when unauthenticated) and verifies `user_id` ownership (`404` on cross-student access).
- `GET /api/v1/teaching/media/video/{asset_id}` supports **HTTP `Range` (`206 Partial Content`)** for HTML5 `<video>` seeking, with `X-Content-Type-Options: nosniff` and `Cache-Control: private, max-age=3600`.
- Frontend fetches media via `Authorization: Bearer <token>` into Blob URLs (`fetchAuthenticatedMediaBlobUrl`) so tokens never leak into query strings.
