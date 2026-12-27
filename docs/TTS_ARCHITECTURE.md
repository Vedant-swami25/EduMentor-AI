# EduMentorAI — TTS Architecture (Phase 3)

## 1. Provider & Verified Models

Official Google Gemini API Text-to-Speech (`v1beta/models/{model}:generateContent`):

| Role | Exact Model ID | Status |
|---|---|---|
| Primary TTS | `gemini-3.8-flash-tts` | Verified current via `ai.google.dev` |
| Fallback TTS | `gemini-3.8-flash-lite-tts` | Verified current via `ai.google.dev` (only attempted after independent free-tier quota check) |

No retired models (`gemini-2.5-*`, `gemini-3.1-flash-tts-preview`) are used.

## 2. Module Layout (`backend/app/ai/tts/`)

- `voice_registry.py` — 8 official Gemini prebuilt voices (`Kore`, `Puck`, `Aoede`, `Charon`, `Fenrir`, `Leda`, `Zephyr`, `Orus`) decoupled from lesson generation with language metadata (`en`, `hi`, `hinglish`, extensible for regional languages).
- `speech_segmenter.py` — Paragraph- and sentence-aware splitter supporting English punctuation (`. ! ?`) and Hindi Devanagari danda (`।`).
- `audio_validator.py` — Validates existence, WAV header readability, non-zero frames, minimum duration, and truncation detection relative to word count. Wraps raw PCM (`audio/L16`) into RIFF WAV.
- `audio_cache.py` — Deterministic SHA-256 cache key over `(model, voice_id, language, style_hint, normalized_text)` backed by `D:\EduMentorAI\generated\audio\` and `audio_assets`.
- `usage_guard.py` — Independent per-model RPM/RPD ledger (`tts_usage_records`) plus hard free-tier billing confirmation gate.
- `gemini_tts_provider.py` — REST client using `responseModalities: ["AUDIO"]` and `speechConfig.voiceConfig.prebuiltVoiceConfig.voiceName`. Stops immediately on daily quota exhaustion without retry loops.
- `tts_service.py` — Orchestrates cache → guard → primary → independent fallback → validation → local `D:\` storage → viseme lip-sync timeline.

## 3. Multilingual Support

- English (`en`), Hindi (`hi`, Devanagari script), and Hinglish (`hinglish`) style prompts instruct clear teacher pacing while keeping scientific/technical terms crisp.
- Adding regional languages later requires only appending language codes to `voice_registry.py` and style notes in `tts_service._build_style_hint()`.
