# EduMentorAI — Phase 3 Repository, Hardware & Provider Audit

**Date:** 2026-12-28  
**Scope:** Pre-implementation audit for Phase 3 (AI Teacher, Multilingual TTS, Local Avatar Animation, Educational Visuals & FFmpeg Video Composition).

## 1. Status of Prior Phases

| Phase | Automated Status | Live External Status |
|---|---|---|
| Phase 1 (Foundation, Auth, Curriculum, Theme, Onboarding) | Verified (`pytest`, `vitest`, `tsc`, `eslint`, `next build` all passing) | Neon DB migrations `004`–`006` pending user `neon login` |
| Centralized Local Storage (`D:\EduMentorAI\`) | Verified (27 dirs exist, upload/download/isolation/delete tested) | Active & ready for Phase 3 media outputs |
| Phase 2 (AI Orchestrator, Docs, RAG, Teaching Room) | Verified (`33/33` backend tests, `21/21` frontend tests, `ruff`, `build` passing) | `MISTRAL_API_KEY` verified for `mistral-embed` (`1024`-d); `NVIDIA_API_KEY` returns `404` on locked model inference for this account; `GROQ_API_KEY` returns `404` for `llama-3.3-70b-versatile`; `GEMINI_API_KEY` unset |

**Blockers noted honestly (do not silently ignore):**
1. `GEMINI_API_KEY` is **not set** in `.env` → live Gemini TTS calls cannot run until configured and free-tier billing is verified by the owner.
2. `NVIDIA_API_KEY` authenticates (`HTTP 200` on `/models`) but `nvidia/nemotron-3-ultra-550b-a55b` returns `HTTP 404` for this account → script generation includes a deterministic template fallback from existing Phase 2 `StructuredLesson` JSON when Nemotron is unavailable/unconfigured, while still routing live calls exclusively to the locked Nemotron model when available.
3. Live Neon PostgreSQL migrations `004`–`006` remain pending user `neon login` (legacy migration `003` still contains `VECTOR(1536)` and must be audited before running on a blank Postgres DB).

## 2. Reusable Existing Components

- `backend/app/services/storage/` (`StorageService`, `LocalStorageAdapter`, `paths.py`, `FileService`) — already has `D:\EduMentorAI\generated\{videos,audio,images,diagrams,reports}`, `avatars\{models,animations,assets}`, and `processing\{temporary_files,intermediate_files,thumbnails}`.
- `backend/app/ai/orchestrator/` (`EduMentorOrchestrator`, `ProviderRegistry`, `UsageTracker`, `execute_with_retry`, `extract_json_object`).
- `backend/app/db/models/teaching.py` (`TeachingLesson`, `AIUsageLog`) — Phase 3 extends `TeachingLesson` via foreign keys rather than duplicating it.
- `backend/app/db/repositories/learning_events.py` — append-only activity tracking.
- `backend/app/api/v1/deps.py` (`get_current_user`) — auth guard for all media routes and streaming endpoints.
- `frontend/src/app/(dashboard)/teaching-room/page.tsx` & `frontend/src/lib/api/teaching.ts` — Phase 3 integrates directly below the structured 12-section lesson.

## 3. Local Hardware & Media Tooling Audit

| Component | Detected Value | Implication for Phase 3 |
|---|---|---|
| **GPU** | `NVIDIA GeForce RTX 3050 A Laptop GPU` (`4094 MiB` / ~4 GB VRAM, driver `572.40`) | Too small for reliable heavy diffusion video/avatar models (SadTalker/LivePortrait/Wan). Use a lightweight 2D rigged vector-style avatar rendered with Pillow/NumPy (fast CPU rendering, 0 MB VRAM risk). |
| **FFmpeg** | Not on system `PATH`; **bundled `imageio_ffmpeg` FFmpeg `7.1-essentials_build` IS installed** at `...imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe` | Resolve `FFMPEG_PATH` first, then automatically fall back to `imageio_ffmpeg.get_ffmpeg_exe()`. |
| **Python packages installed** | `PIL` (Pillow), `numpy`, `scipy`, `cv2`, `torch`, `google.genai`, `imageio_ffmpeg`, `fitz` (PyMuPDF), `wave` (stdlib) | Full capability for audio validation, WAV concatenation/VAD, programmatic diagrams/graphs, avatar rendering, and FFmpeg video composition with zero extra installs! |
| **Missing packages (not required)** | `matplotlib`, `cairosvg`, `pydub`, `soundfile`, `rhubarb`, `moviepy` | Programmatic Pillow + NumPy visual/graph rendering replaces Matplotlib cleanly without bloating dependencies. |
| **Windows Fonts** | `Nirmala.ttc` (Devanagari/Hindi + Latin), `segoeui.ttf`, `segoeuib.ttf`, `arial.ttf`, `cambria.ttc`, `consola.ttf` | Native English, Hindi (Devanagari), and Hinglish slide/caption rendering with zero font downloads. |
| **Frontend packages** | `next 16.3.4`, `react 19.2.8`, Tailwind v4 | Use native HTML5 `<video>`, WebVTT `<track>`, and lightweight inline SVG avatar preview (zero heavy Three.js/Remotion bundle bloat). |

## 4. Official Gemini TTS Verification (`ai.google.dev`)

Verified via web search against official Google documentation:

- **Primary model ID:** `gemini-3.8-flash-tts` (confirmed current flagship expressive TTS model; 100+ languages).
- **Fallback model ID:** `gemini-3.8-flash-lite-tts` (confirmed current high-throughput cost-efficient successor to deprecated preview builds).
- **REST Endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
  - Payload uses `generationConfig.responseModalities: ["AUDIO"]` and `generationConfig.speechConfig.voiceConfig.prebuiltVoiceConfig.voiceName`.
- **Prebuilt Voices:** `Kore`, `Puck`, `Aoede`, `Fenrir`, `Charon`, `Zephyr`, `Leda`, `Orus`, etc.
- **Published Token Pricing (Paid Tier reference for budget estimates):**
  - Through Dec 31, 2026: `gemini-3.8-flash-tts` `$0.50`/1M input, `$9.00`/1M audio output; `gemini-3.8-flash-lite-tts` `$0.50`/1M input, `$6.00`/1M audio output.
  - Starting Jan 1, 2027: `gemini-3.8-flash-tts` `$1.00`/1M input, `$18.00`/1M audio output; `gemini-3.8-flash-lite-tts` `$1.00`/1M input, `$12.00`/1M audio output.
- **Free Tier Reality:** Google AI Studio offers a Free Tier with limited RPM/RPD (exact limits vary per project and free-tier data may be used to improve services). **The application cannot programmatically verify whether a Google Cloud billing account is linked.** Therefore, Phase 3 enforces a hard safety gate: `GEMINI_TTS_FREE_TIER_CONFIRMED=false` by default — blocking live outbound TTS calls until the owner confirms free-tier-only status in Google AI Studio.

## 5. Gaps to Close in Phase 3

1. Add Phase 3 settings (`GEMINI_TTS_*`, free-tier gate, RPM/RPD limits, avatar & FFmpeg resolver).
2. Add additive DB schema (`007_phase3_media_pipeline.py`) for segments, audio assets, video assets, avatars, background jobs, and TTS usage logs.
3. Build modular `backend/app/ai/{tts,avatar,visuals,video}/` services reusing `StorageService` and `TeachingLesson`.
4. Add authenticated media/TTS/avatar/job API endpoints with HTTP Range streaming for `<video>` seek.
5. Add `MediaTeacherPanel` inside the existing Teaching Room UI with explicit user-triggered generation, live SVG avatar preview, progress polling, and synchronized captions.
