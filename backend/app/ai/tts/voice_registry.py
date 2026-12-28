"""Self-hosted Mithi v1 Edge voice registry (Apache-2.0, zero external APIs)."""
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


# 10 verified speakers bundled in Oomni/mithi-v1-edge
_ALL_LANGS = ("en", "hi", "hinglish", "mr", "bn", "gu", "kn", "ml", "or", "pa", "ta", "te")

VOICE_CATALOG: tuple[VoiceProfile, ...] = (
    VoiceProfile(
        voice_id="charvi",
        display_name="Charvi — Warm Teacher",
        tone="Warm, clear, encouraging",
        style_hint="Balanced pacing for step-by-step explanations.",
        recommended_languages=_ALL_LANGS,
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="satvik",
        display_name="Satvik — Energetic Explainer",
        tone="Clear, approachable, steady",
        style_hint="Great for math, science, and quick recaps.",
        recommended_languages=_ALL_LANGS,
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="ahana",
        display_name="Ahana — Calm Mentor",
        tone="Soft, patient, articulate",
        style_hint="Comfortable for long reading and deep concepts.",
        recommended_languages=_ALL_LANGS,
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="anirban",
        display_name="Anirban — Scholarly Narrator",
        tone="Measured, calm, clear",
        style_hint="Suited for structured textbook narration.",
        recommended_languages=_ALL_LANGS,
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="vaidehi",
        display_name="Vaidehi — Friendly Tutor",
        tone="Gentle, bright, supportive",
        style_hint="Helpful for foundational classes and revisions.",
        recommended_languages=_ALL_LANGS,
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="nakul",
        display_name="Nakul — Focused Coach",
        tone="Crisp, confident, direct",
        style_hint="Well suited for exam preparation and formulas.",
        recommended_languages=_ALL_LANGS,
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="malini",
        display_name="Malini — Bright Presenter",
        tone="Expressive, natural, clear",
        style_hint="Engaging delivery for examples and stories.",
        recommended_languages=_ALL_LANGS,
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="vasant",
        display_name="Vasant — Steady Lecturer",
        tone="Balanced, calm, even",
        style_hint="Ideal for detailed explanations and summaries.",
        recommended_languages=_ALL_LANGS,
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="jahnavi",
        display_name="Jahnavi — Gentle Guide",
        tone="Warm, slow-paced, clear",
        style_hint="Easy to follow for new topics.",
        recommended_languages=_ALL_LANGS,
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="siddhant",
        display_name="Siddhant — Concept Explainer",
        tone="Clear, articulate, calm",
        style_hint="Strong clarity for technical terms.",
        recommended_languages=_ALL_LANGS,
        gender_hint="male",
    ),
)

_VOICE_MAP = {v.voice_id: v for v in VOICE_CATALOG}


def list_voices(language: str | None = None) -> list[dict[str, Any]]:
    if not language:
        return [v.to_dict() for v in VOICE_CATALOG]
    lang = language.lower().strip()
    matched = [v for v in VOICE_CATALOG if lang in v.recommended_languages]
    return [v.to_dict() for v in (matched or VOICE_CATALOG)]


def get_voice(voice_id: str) -> VoiceProfile:
    key = (voice_id or "").lower().strip()
    if key in _VOICE_MAP:
        return _VOICE_MAP[key]
    return _VOICE_MAP["charvi"]


def is_valid_voice(voice_id: str) -> bool:
    return (voice_id or "").lower().strip() in _VOICE_MAP
