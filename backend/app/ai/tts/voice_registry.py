"""Self-hosted Mithi v1 Edge voice registry (Apache-2.0, zero external APIs)
with language-specific voice configurations for Hindi, Hinglish, English, and Marathi.
"""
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

    def to_dict(self, *, is_default: bool = False) -> dict[str, Any]:
        return {
            "voice_id": self.voice_id,
            "display_name": self.display_name,
            "tone": self.tone,
            "style_hint": self.style_hint,
            "recommended_languages": list(self.recommended_languages),
            "gender_hint": self.gender_hint,
            "is_default_for_language": is_default,
        }


# 10 verified speakers bundled in Oomni/mithi-v1-edge
_ALL_LANGS = ("en", "hi", "hinglish", "mr", "bn", "gu", "kn", "ml", "or", "pa", "ta", "te")

# Language-specific default voices and priority ordering.
# Notes:
# - Hindi ('hi'): 'ahana' has the most measured pacing (4.35s on our Hindi+tech test
#   sentence vs 4.25s female / 3.92-4.05s male) and is Oomni's documented Hindi reference.
# - Hinglish ('hinglish'): 'charvi' provides balanced warmth and pacing (4.25s) across
#   mixed Devanagari Hindi + English scientific terms.
# - English ('en'): 'charvi' remains default female; 'anirban' is Oomni's English reference male.
# - Marathi ('mr'): 'vaidehi' provides clear, friendly pacing.
DEFAULT_VOICE_BY_LANGUAGE: dict[str, str] = {
    "hi": "ahana",
    "hinglish": "charvi",
    "en": "charvi",
    "mr": "vaidehi",
}

LANGUAGE_VOICE_PRIORITY: dict[str, tuple[str, ...]] = {
    "hi": ("ahana", "charvi", "vaidehi", "malini", "jahnavi", "satvik", "anirban", "siddhant", "vasant", "nakul"),
    "hinglish": ("charvi", "ahana", "vaidehi", "malini", "satvik", "anirban", "siddhant", "jahnavi", "vasant", "nakul"),
    "en": ("charvi", "anirban", "ahana", "siddhant", "malini", "satvik", "vaidehi", "nakul", "vasant", "jahnavi"),
    "mr": ("vaidehi", "ahana", "charvi", "malini", "jahnavi", "anirban", "satvik", "vasant", "siddhant", "nakul"),
}

VOICE_CATALOG: tuple[VoiceProfile, ...] = (
    VoiceProfile(
        voice_id="charvi",
        display_name="Charvi — Warm Teacher",
        tone="Warm, clear, encouraging",
        style_hint="Balanced pacing for step-by-step Hinglish and English lessons.",
        recommended_languages=_ALL_LANGS,
        gender_hint="female",
    ),
    VoiceProfile(
        voice_id="ahana",
        display_name="Ahana — Calm Hindi Mentor",
        tone="Calm, measured, articulate",
        style_hint="Measured Hindi pacing well suited for explanations and reading.",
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
        voice_id="anirban",
        display_name="Anirban — Scholarly Narrator",
        tone="Measured, calm, clear",
        style_hint="Suited for structured textbook narration and English lessons.",
        recommended_languages=_ALL_LANGS,
        gender_hint="male",
    ),
    VoiceProfile(
        voice_id="vaidehi",
        display_name="Vaidehi — Friendly Tutor",
        tone="Gentle, bright, supportive",
        style_hint="Helpful for foundational classes, Marathi, and revisions.",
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


def is_voice_compatible(voice_id: str | None, language: str | None) -> bool:
    """Return True only when voice exists AND supports the requested language."""
    key = (voice_id or "").lower().strip()
    if key not in _VOICE_MAP:
        return False
    lang = (language or "en").lower().strip()
    return lang in _VOICE_MAP[key].recommended_languages


def get_default_voice_for_language(language: str | None = None) -> str:
    """Return the recommended default Mithi voice for the given language."""
    lang = (language or "en").lower().strip()
    candidate = DEFAULT_VOICE_BY_LANGUAGE.get(lang, "charvi")
    if is_voice_compatible(candidate, lang):
        return candidate
    compatible = [v.voice_id for v in VOICE_CATALOG if lang in v.recommended_languages]
    return compatible[0] if compatible else "charvi"


def get_language_voice_config(language: str | None = None) -> dict[str, Any]:
    """Return voice routing defaults and strictly compatible ordered voices for a language."""
    lang = (language or "en").lower().strip()
    compatible_ids = {v.voice_id for v in VOICE_CATALOG if lang in v.recommended_languages}
    priority = LANGUAGE_VOICE_PRIORITY.get(lang, tuple(v.voice_id for v in VOICE_CATALOG))
    ordered = [vid for vid in priority if vid in compatible_ids]
    for v in VOICE_CATALOG:
        if v.voice_id in compatible_ids and v.voice_id not in ordered:
            ordered.append(v.voice_id)
    default_id = DEFAULT_VOICE_BY_LANGUAGE.get(lang)
    if not default_id or default_id not in compatible_ids:
        default_id = ordered[0] if ordered else None
    return {
        "language": lang,
        "default_voice_id": default_id,
        "recommended_order": ordered,
        "recommended_female": [vid for vid in ordered if _VOICE_MAP[vid].gender_hint == "female"][:3],
        "recommended_male": [vid for vid in ordered if _VOICE_MAP[vid].gender_hint == "male"][:3],
    }


def list_voices(language: str | None = None) -> list[dict[str, Any]]:
    if not language:
        return [v.to_dict(is_default=(v.voice_id == "charvi")) for v in VOICE_CATALOG]
    lang = language.lower().strip()
    cfg = get_language_voice_config(lang)
    ordered_ids: list[str] = cfg["recommended_order"]
    default_id: str | None = cfg["default_voice_id"]
    return [
        _VOICE_MAP[vid].to_dict(is_default=(vid == default_id))
        for vid in ordered_ids
        if vid in _VOICE_MAP
    ]


def validate_voice_for_language(
    voice_id: str | None, language: str | None
) -> VoiceProfile:
    """Validate an explicit voice against the requested language.

    - ``None`` or blank selects the language's default compatible voice.
    - Unknown or incompatible explicit ``voice_id`` raises ``ValueError``.
    """
    lang = (language or "en").lower().strip()
    key = (voice_id or "").lower().strip()
    if not key:
        default_id = get_language_voice_config(lang)["default_voice_id"]
        if not default_id or default_id not in _VOICE_MAP:
            raise ValueError(f"No compatible teacher voices are available for language '{lang}'.")
        return _VOICE_MAP[default_id]
    if key not in _VOICE_MAP:
        raise ValueError(f"Voice '{voice_id}' is not a valid teacher voice.")
    voice = _VOICE_MAP[key]
    if lang not in voice.recommended_languages:
        raise ValueError(
            f"Voice '{voice.voice_id}' is not compatible with language '{lang}'."
        )
    return voice


def get_voice(voice_id: str | None, language: str | None = None) -> VoiceProfile:
    key = (voice_id or "").lower().strip()
    if key in _VOICE_MAP:
        if language is None or is_voice_compatible(key, language):
            return _VOICE_MAP[key]
    return _VOICE_MAP[get_default_voice_for_language(language)]


def is_valid_voice(voice_id: str) -> bool:
    return (voice_id or "").lower().strip() in _VOICE_MAP
