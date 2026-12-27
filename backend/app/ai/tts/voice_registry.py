"""Configurable Gemini prebuilt voice registry (decoupled from lesson generation)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VoiceProfile:
    voice_id: str
    display_name: str
    tone: str
    style_hint: str
    recommended_languages: tuple[str, ...]
    gender_hint: str = "neutral"

    def to_dict(self) -> dict[str, Any]:
        return {
            "voice_id": self.voice_id,
            "display_name": self.display_name,
            "tone": self.tone,
            "style_hint": self.style_hint,
            "recommended_languages": list(self.recommended_languages),
            "gender_hint": self.gender_hint,
        }


# Official Gemini prebuilt voice names verified from ai.google.dev
VOICE_CATALOG: tuple[VoiceProfile, ...] = (
    VoiceProfile(
        voice_id="Kore",
        display_name="Kore — Warm Teacher",
        tone="Firm, warm, clear",
        style_hint="Speak clearly like an encouraging teacher at a steady pace.",
        recommended_languages=("en", "hi", "hinglish"),
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="Puck",
        display_name="Puck — Energetic Explainer",
        tone="Upbeat, approachable",
        style_hint="Explain concepts enthusiastically with natural pauses.",
        recommended_languages=("en", "hinglish"),
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="Aoede",
        display_name="Aoede — Calm Mentor",
        tone="Smooth, breezy, patient",
        style_hint="Read patiently and clearly for deep comprehension.",
        recommended_languages=("en", "hi", "hinglish"),
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="Charon",
        display_name="Charon — Scholarly Narrator",
        tone="Informative, measured",
        style_hint="Deliver authoritative yet friendly textbook narration.",
        recommended_languages=("en", "hi"),
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="Fenrir",
        display_name="Fenrir — Dynamic Coach",
        tone="Expressive, confident",
        style_hint="Emphasize key exam formulas and takeaways clearly.",
        recommended_languages=("en", "hinglish"),
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="Leda",
        display_name="Leda — Friendly Tutor",
        tone="Youthful, gentle",
        style_hint="Guide younger students gently with simple pacing.",
        recommended_languages=("en", "hi", "hinglish"),
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="Zephyr",
        display_name="Zephyr — Bright Presenter",
        tone="Bright, articulate",
        style_hint="Present step-by-step concepts crisply and clearly.",
        recommended_languages=("en", "hi", "hinglish"),
        gender_hint="neutral",
    ),
    VoiceProfile(
        voice_id="Orus",
        display_name="Orus — Steady Lecturer",
        tone="Steady, calm",
        style_hint="Keep a balanced lecture cadence suitable for revision.",
        recommended_languages=("en", "hi"),
        gender_hint="male",
    ),
)

_VOICE_MAP = {v.voice_id: v for v in VOICE_CATALOG}


def list_voices(language: str | None = None) -> list[dict[str, Any]]:
    if not language:
        return [v.to_dict() for v in VOICE_CATALOG]
    lang = language.lower().strip()
    matched = [v for v in VOICE_CATALOG if lang in v.recommended_languages]
    # Always allow full catalog fallback for extensible regional languages
    return [v.to_dict() for v in (matched or VOICE_CATALOG)]


def get_voice(voice_id: str) -> VoiceProfile:
    if voice_id in _VOICE_MAP:
        return _VOICE_MAP[voice_id]
    return _VOICE_MAP["Kore"]


def is_valid_voice(voice_id: str) -> bool:
    return voice_id in _VOICE_MAP
