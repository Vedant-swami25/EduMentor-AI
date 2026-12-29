"""Extensible realistic human teacher avatar registry & internal subject selector.

Supports 5 realistic human presenter slots under
``<LOCAL_STORAGE_ROOT>/avatars/presenters/``:
- ``male_teacher_01``   — Math, Physics, Computer Science, Engineering
- ``male_teacher_02``   — Senior Science, Chemistry, Exam Prep
- ``female_teacher_01`` — Biology, English, Primary & Middle School
- ``female_teacher_02`` — History, Economics, Literature, Humanities
- ``teacher_05``        — Geography, Coding, Logic, General Studies

Legacy IDs (``ananya_2d``, ``arjun_2d``) remain valid aliases for backward
compatibility with existing database records and API clients.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.avatar.photoreal_renderer import find_presenter_pose
from app.db.models.media import AvatarConfiguration


@dataclass(frozen=True)
class AvatarPreset:
    id: str
    display_name: str
    description: str
    recommended_voice_id: str
    style: dict[str, Any]
    gender: str = "female"
    subjects: tuple[str, ...] = ()


DEFAULT_AVATAR_PRESETS: tuple[AvatarPreset, ...] = (
    AvatarPreset(
        id="female_teacher_01",
        display_name="Ananya (Science & English Mentor)",
        description="Warm, friendly animated human teacher for Biology, English, and foundational concepts.",
        recommended_voice_id="charvi",
        gender="female",
        subjects=("biology", "english", "science", "evs", "hindi", "social studies"),
        style={
            "skin": "#F2C6A0",
            "skin_shadow": "#D9A882",
            "hair": "#261B17",
            "hair_style": "long",
            "outfit": "#1E3A5F",
            "outfit_accent": "#D4AF37",
            "collar": "#F8FAFC",
            "bg_top": "#141C28",
            "bg_bottom": "#0A0E14",
            "glasses": False,
        },
    ),
    AvatarPreset(
        id="male_teacher_01",
        display_name="Arjun (Mathematics & Physics Presenter)",
        description="Clear, engaging animated human teacher for Mathematics, Physics, and Computer Science.",
        recommended_voice_id="satvik",
        gender="male",
        subjects=("mathematics", "maths", "math", "physics", "probability", "algebra", "geometry", "computer science", "coding", "engineering"),
        style={
            "skin": "#E6B48C",
            "skin_shadow": "#CC9870",
            "hair": "#1F2937",
            "hair_style": "short",
            "outfit": "#1B3B36",
            "outfit_accent": "#D4AF37",
            "collar": "#F8FAFC",
            "bg_top": "#141C28",
            "bg_bottom": "#0A0E14",
            "glasses": False,
        },
    ),
    AvatarPreset(
        id="male_teacher_02",
        display_name="Prof. Vikram (Chemistry & Exam Specialist)",
        description="Experienced animated human professor for Chemistry, Calculus, and Board Exam prep.",
        recommended_voice_id="satvik",
        gender="male",
        subjects=("chemistry", "calculus", "trigonometry", "exam", "mechanics", "thermodynamics"),
        style={
            "skin": "#D9A47E",
            "skin_shadow": "#BE8A65",
            "hair": "#374151",
            "hair_style": "short",
            "outfit": "#2B303A",
            "outfit_accent": "#D4AF37",
            "collar": "#F8FAFC",
            "bg_top": "#141C28",
            "bg_bottom": "#0A0E14",
            "glasses": True,
        },
    ),
    AvatarPreset(
        id="female_teacher_02",
        display_name="Prof. Meera (Humanities & Economics)",
        description="Calm, engaging animated human professor for History, Civics, Economics, and Literature.",
        recommended_voice_id="charvi",
        gender="female",
        subjects=("history", "economics", "civics", "geography", "literature", "commerce", "accountancy", "political science"),
        style={
            "skin": "#E6B692",
            "skin_shadow": "#CC9B77",
            "hair": "#271C19",
            "hair_style": "long",
            "outfit": "#4A1E2D",
            "outfit_accent": "#D4AF37",
            "collar": "#F8FAFC",
            "bg_top": "#141C28",
            "bg_bottom": "#0A0E14",
            "glasses": True,
        },
    ),
    AvatarPreset(
        id="teacher_05",
        display_name="Rohan (General & Applied Learning)",
        description="Approachable animated human educator for interdisciplinary and independent learning topics.",
        recommended_voice_id="satvik",
        gender="male",
        subjects=("general", "logic", "data science", "environment", "technology", "ai"),
        style={
            "skin": "#F0C8A8",
            "skin_shadow": "#D8AD8A",
            "hair": "#1C1C22",
            "hair_style": "short",
            "outfit": "#1B433E",
            "outfit_accent": "#D4AF37",
            "collar": "#F8FAFC",
            "bg_top": "#141C28",
            "bg_bottom": "#0A0E14",
            "glasses": False,
        },
    ),
)

# Backward-compatible aliases for legacy DB rows and frontend defaults
_LEGACY_ALIASES: dict[str, str] = {
    "ananya_2d": "female_teacher_01",
    "arjun_2d": "male_teacher_01",
    "ananya": "female_teacher_01",
    "arjun": "male_teacher_01",
}

_PRESET_MAP = {p.id: p for p in DEFAULT_AVATAR_PRESETS}


def get_avatar_preset(avatar_id: str | None) -> AvatarPreset:
    key = (avatar_id or "").strip().lower()
    canonical = _LEGACY_ALIASES.get(key, key)
    if canonical in _PRESET_MAP:
        return _PRESET_MAP[canonical]
    return DEFAULT_AVATAR_PRESETS[0]


def select_teacher_for_lesson(
    *,
    subject: str | None = None,
    topic: str | None = None,
    preferred_avatar_id: str | None = None,
) -> AvatarPreset:
    """Internal subject-aware teacher selector that prefers installed realistic portraits.

    Never returns an unavailable placeholder when a realistic portrait exists on disk.
    """
    if preferred_avatar_id:
        explicit = get_avatar_preset(preferred_avatar_id)
        if find_presenter_pose(explicit.id) is not None:
            return explicit

    haystack = f"{subject or ''} {topic or ''}".lower()
    # Check exact subject/topic match among teachers with verified portraits on disk
    for preset in DEFAULT_AVATAR_PRESETS:
        if any(kw in haystack for kw in preset.subjects):
            if find_presenter_pose(preset.id) is not None:
                return preset

    # Fallback to any teacher with a verified portrait on disk
    for preset in DEFAULT_AVATAR_PRESETS:
        if find_presenter_pose(preset.id) is not None:
            return preset

    return get_avatar_preset(preferred_avatar_id)


async def ensure_default_avatars(session: AsyncSession) -> list[AvatarConfiguration]:
    """Idempotently seed realistic presenter configs while keeping legacy IDs intact."""
    rows: list[AvatarConfiguration] = []
    for preset in DEFAULT_AVATAR_PRESETS:
        existing = (
            await session.execute(
                select(AvatarConfiguration).where(AvatarConfiguration.id == preset.id)
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = AvatarConfiguration(
                id=preset.id,
                display_name=preset.display_name,
                engine_type="2d_vector",
                description=preset.description,
                recommended_voice_id=preset.recommended_voice_id,
                style_json=preset.style,
                is_active=True,
            )
            session.add(existing)
        rows.append(existing)
    await session.flush()
    return rows
