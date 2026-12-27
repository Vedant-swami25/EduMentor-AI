# EduMentorAI — Local AI Teacher Avatar & Lip-Sync Architecture (Phase 3)

## 1. Selected Technology

**Lightweight 2D Rigged Vector-Style Character Engine (Pillow + NumPy)** running on CPU with **0 MB GPU VRAM** required.

### Why Not Diffusion/Heavy 3D Models?
Target development hardware is `NVIDIA GeForce RTX 3050 A Laptop GPU` (`4094 MiB` / ~4 GB VRAM, 16 GB RAM). Large diffusion talking-head models (SadTalker/LivePortrait/Wan) risk VRAM OOM crashes and very slow render times on 4 GB VRAM. Paid cloud avatar services (HeyGen, Tavus, Veo) are explicitly prohibited.

| Metric | Lightweight 2D Engine | Heavy Diffusion (Rejected) |
|---|---|---|
| VRAM Used | **0 MB** | 6–16+ GB (OOM risk on 4 GB) |
| Paid Cloud Cost | **$0** | Per-minute billing |
| Artifact / Hallucination Risk | None (deterministic) | High |
| Control Over Expressions & Gestures | Exact programmatic control | Stochastic |
| Live Browser Preview | Instant inline SVG | Not possible |

## 2. Seeded Teacher Personas (`avatar_registry.py`)

- **`ananya_2d`** — Ananya (2D Mentor), navy blazer, glasses, warm lighting, default voice `Kore`.
- **`arjun_2d`** — Arjun (2D Presenter), emerald blazer, crisp lighting, default voice `Puck`.

## 3. Supported Animation Features (`avatar_renderer.py`)

- Natural periodic eye blinking (~every 3.7s) & subtle gaze drift.
- Breathing idle loop & energy-scaled head bob while speaking.
- **6 facial expressions:** `neutral`, `happy`, `encouraging`, `thinking`, `explaining`, `emphasizing`.
- **5 hand gestures:** `idle`, `explaining`, `pointing`, `welcoming`, `summarizing`.
- **8 viseme mouth shapes:** `SIL`, `A`, `E`, `I`, `O`, `U`, `FV`, `MBP`.

## 4. Honest Lip-Sync Method (`lipsync.py`)

- **Default (`grapheme_vad_viseme`):** Maps English, Hinglish, and Hindi Devanagari characters into 8 viseme shapes with explicit pause handling (`,`, `.`, `?`, `!`, `।`), gated by real WAV RMS energy envelope so silence keeps the mouth closed.
- **Fallback (`amplitude_fallback`):** Used strictly when narration text is unavailable; explicitly labeled in `audio_assets.lipsync_method` and `video_assets.lipsync_method`.
- **Transparency:** EduMentorAI does **not** claim phoneme-level forced alignment when using `grapheme_vad_viseme`.
