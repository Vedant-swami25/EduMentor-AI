# EduMentorAI — Phase 3 Implementation Plan

## 1. Execution Sequence

1. **Config & Database Foundation**
   - Update `backend/app/core/config.py`, `.env.example`, and `backend/.env.example` with Gemini TTS (`gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts`), strict free-tier guards, FFmpeg resolver, and avatar defaults.
   - Create `backend/app/db/models/media.py` (`LessonSegment`, `AudioAsset`, `VideoAsset`, `AvatarConfiguration`, `MediaGenerationJob`, `TTSUsageRecord`).
   - Export models in `backend/app/db/models/__init__.py`.
   - Add additive migration `backend/alembic/versions/007_phase3_media_pipeline.py`.

2. **Gemini TTS Service (`backend/app/ai/tts/`)**
   - `voice_registry.py`: Configurable Gemini prebuilt voice catalog with language/persona metadata.
   - `speech_segmenter.py`: Sentence/paragraph-aware narration splitter.
   - `audio_validator.py`: Validates file existence, non-empty size, WAV header readability, duration plausibility, truncation check.
   - `audio_cache.py`: SHA-256 cache key combining normalized text, language, voice ID, model ID, and style.
   - `usage_guard.py`: Independent per-model RPM/RPD & free-tier confirmation gate backed by `tts_usage_records`.
   - `gemini_tts_provider.py`: REST client for `v1beta/models/{model}:generateContent` (`responseModalities: ["AUDIO"]`), PCM→WAV wrapping, controlled 429 handling (no retry on exhausted daily quota).
   - `tts_service.py`: Centralized orchestrator with cache check → budget check → primary `gemini-3.8-flash-tts` → optional free-tier fallback `gemini-3.8-flash-lite-tts` → validate → store on `D:\EduMentorAI\generated\audio\`.

3. **Structured Teaching Script Planner (`backend/app/ai/video/script_builder.py`)**
   - Converts Phase 2 `StructuredLesson` into validated Pydantic `TeachingScript` containing ordered `SegmentSpec` entries: narration text, caption text, visual type & payload, layout type (`teacher_focused`, `teacher_and_diagram`, `full_visual`, `formula_focused`, `summary_layout`), avatar expression & gesture, estimated duration, and source references.
   - Enforces language fidelity (`en`, `hi`, `hinglish`) and splits lessons exceeding **600 seconds (10 minutes)** into numbered parts (`part_1`, `part_2`, …).
   - Uses Nemotron when live & configured; provides deterministic structured conversion from the already-generated `StructuredLesson` without inventing facts when Nemotron is unavailable.

4. **Local 2D AI Teacher Avatar & Lip-Sync (`backend/app/ai/avatar/`)**
   - `avatar_registry.py`: Lightweight 2D teacher personas (`ananya_2d`, `arjun_2d`) + SVG asset export to `D:\EduMentorAI\avatars\models\`.
   - `lipsync.py`: Honest `grapheme_vad_viseme` alignment (English/Devanagari/Hinglish text → 8-shape viseme cues gated by WAV RMS energy envelope) + explicit `amplitude_fallback` when text is absent.
   - `avatar_renderer.py`: Crisp Pillow/NumPy 2D rigged character renderer supporting blinking, eye movement, head bob/tilt, breathing idle, 6 facial expressions, 5 hand gestures, and 8 viseme mouth shapes (0 MB VRAM required).

5. **Educational Visual Generator (`backend/app/ai/visuals/visual_generator.py`)**
   - Generates subject-aware 1280×720 PNG diagrams/slides with native `Nirmala.ttc` (Hindi + English) and `Segoe UI` / `Cambria` / `Consolas` fonts: title slide, formula card, concept/process flow diagram, coordinate graph plot, bullet/example board, summary board.
   - Stores outputs under `D:\EduMentorAI\generated\diagrams\`.

6. **FFmpeg Video Composer & Background Job Runner (`backend/app/ai/video/`)**
   - `ffmpeg_utils.py`: Resolves `settings.FFMPEG_PATH` or bundled `imageio_ffmpeg.get_ffmpeg_exe()`; provides WAV duration probing and segment concatenation.
   - `caption_builder.py`: Generates synchronized WebVTT (`.vtt`) captions across segment offsets.
   - `video_composer.py`: Streams composited 1280×720 (16:9) frames (dynamic non-overlapping layout + animated avatar + educational visual + burned-in readable caption bar) directly into FFmpeg H.264/AAC MP4.
   - `job_runner.py`: Persistent background job lifecycle (`queued` → `planning` → `script_generation` → `audio_generation` → `avatar_rendering` → `video_composition` → `completed` / `failed` / `cancelled`), duplicate-job guard, cancel support, and failed-segment retry.

7. **Authenticated API Routes (`backend/app/api/v1/media.py` & `backend/app/schemas/media.py`)**
   - TTS status/voices/usage/preview, avatar configs, lesson script & segments, video job create/list/status/cancel/retry-failed, and Range-capable authenticated streaming for audio/video/captions/thumbnails.

8. **Frontend Teaching Room Integration**
   - `frontend/src/lib/api/media.ts`
   - `frontend/src/components/teaching/MediaTeacherPanel.tsx` (explicit user trigger, voice selector, live animated SVG avatar preview, segment viewer, progress polling, `<video>` player with synchronized WebVTT captions, playback speed, fullscreen, multi-part switcher, retry failed segments).
   - Mounted inside `frontend/src/app/(dashboard)/teaching-room/page.tsx`.

9. **Verification & Documentation**
   - Backend unit + integration tests (`test_phase3_tts_and_avatar.py`, `test_phase3_media_api.py`): mocked Gemini TTS (never spends credits), real WAV validation/cache/quota blocking, real avatar rendering, real diagram/graph generation, **real FFmpeg 16:9 MP4 composition + WebVTT + 10-minute partitioning**, auth & cross-student `404` isolation, and cleanup of `D:\EduMentorAI\` test artifacts.
   - Frontend Vitest test (`media_teacher.test.tsx`), `tsc --noEmit`, `eslint`, `next build`.
   - Write all 6 Phase 3 documentation files.

## 2. Acceptance Criteria

- [ ] Phase 1 and Phase 2 tests remain green with zero regressions.
- [ ] Gemini TTS defaults strictly to `gemini-3.8-flash-tts` / `gemini-3.8-flash-lite-tts` with free-tier confirmation gate and zero automatic paid fallback.
- [ ] Audio cache prevents regenerating identical segment narration.
- [ ] Lightweight 2D avatar renders speaking/idle/viseme/gesture/expression states smoothly without GPU VRAM exhaustion.
- [ ] FFmpeg composes a valid playable 16:9 H.264/AAC MP4 with synchronized captions on `D:\EduMentorAI\generated\videos\`.
- [ ] Lessons > 600s automatically split into ≤10-minute parts without dropping explanations.
- [ ] All media endpoints enforce authentication and student ownership isolation.
- [ ] No video/audio binaries are stored in Postgres or `frontend/public/`.
- [ ] Teaching Room never auto-generates videos on topic open.
