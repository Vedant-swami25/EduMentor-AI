# EduMentorAI — Video Generation & Visual Composition Pipeline (Phase 3)

## 1. End-to-End Pipeline

```text
Phase 2 StructuredLesson (12 sections)
  ↓
script_builder.py  ──► TeachingScript (SegmentSpec[], <= 600s parts)
  ↓
tts_service.py     ──► WAV audio per segment (cached on D:\EduMentorAI\generated\audio\)
  ↓
lipsync.py         ──► Viseme timeline (grapheme_vad_viseme / amplitude_fallback)
  ↓
visual_generator.py──► Subject-aware slide/diagram PNGs (D:\EduMentorAI\generated\diagrams\)
  ↓
avatar_renderer.py ──► Per-frame 2D AI teacher avatar (blinking, expressions, gestures, visemes)
  ↓
caption_builder.py ──► Synchronized WebVTT captions
  ↓
video_composer.py  ──► FFmpeg 7.1 rawvideo pipe → 1280x720 H.264 (yuv420p) + AAC 44.1 kHz MP4
```

## 2. Dynamic Non-Overlapping Layouts

| Layout | Visual Split | Use Case |
|---|---|---|
| `teacher_focused` | 44% avatar / 56% notes | Prerequisites, common mistakes |
| `teacher_and_diagram` | 31% avatar / 69% slide | Intro, main concepts, examples |
| `full_visual` | Full-width diagram + compact corner PiP avatar | Step-by-step flowcharts & graphs |
| `formula_focused` | 70% dark chalkboard formula card / 30% avatar | Math/physics/chemistry equations |
| `summary_layout` | 31% avatar / 69% summary board | Takeaways & next topic |

## 3. Subject-Aware Educational Visuals (`visual_generator.py`)

Zero external paid image APIs or generic stock images. Rendered programmatically via Pillow + Windows native fonts (`Nirmala.ttc` for Hindi Devanagari + Latin, `segoeuib.ttf`, `consolab.ttf`):
- `title_slide`
- `formula_card`
- `concept_diagram` (numbered boxes + directional arrows)
- `graph_plot` (coordinate grid, axes, linear/quadratic/sine curves)
- `bullet_board`
- `summary_board`

## 4. FFmpeg Resolution & Output Spec

- Resolves `FFMPEG_PATH` first; falls back automatically to bundled `imageio_ffmpeg` (**FFmpeg `7.1-essentials_build`**).
- Standard output: **1280×720 (16:9)**, H.264 (`libx264`, `yuv420p`, `veryfast`, `+faststart`), AAC `44100 Hz` `128k`.
- Frames are piped straight to FFmpeg `stdin` as `rawvideo` `rgb24` so thousands of temporary PNGs never touch disk.
- Hard **10-minute (600s) maximum** per video part via `partition_into_parts()` — long lessons split into `Part 1`, `Part 2`, … without dropping explanations.

## 5. Background Jobs (`job_runner.py`)

Lifecycle: `queued` → `planning` → `script_generation` → `audio_generation` → `avatar_rendering` → `video_composition` → `completed` / `failed` / `cancelled`.

- Duplicate active requests return the existing job via SHA-256 `request_key`.
- Failed segments are recorded in `failed_segment_ids_json` and recoverable via `POST /api/v1/teaching/video-jobs/{job_id}/retry-failed`.
- Temporary files reside strictly in `D:\EduMentorAI\processing\temporary_files\job_<id>\` and are deleted in `finally`.
