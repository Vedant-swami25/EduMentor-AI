"""Seeded lightweight 2D teacher avatar personas (zero paid cloud services)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.media import AvatarConfiguration


@dataclass(frozen=True)
class AvatarPreset:
    id: str
    display_name: str
    description: str
    recommended_voice_id: str
    style: dict[str, Any]


DEFAULT_AVATAR_PRESETS: tuple[AvatarPreset, ...] = (
    AvatarPreset(
        id="ananya_2d",
        display_name="Ananya (2D Mentor)",
        description="Warm, approachable AI teacher rendered locally in 2D with viseme lip-sync and gestures.",
        recommended_voice_id="charvi",
        style={
            "skin": "#F2C6A0",
            "skin_shadow": "#E2AE86",
            "hair": "#2B1E19",
            "hair_style": "long",
            "outfit": "#1E3A8A",
            "outfit_accent": "#38BDF8",
            "collar": "#F8FAFC",
            "bg_top": "#EFF6FF",
            "bg_bottom": "#DBEAFE",
            "glasses": True,
        },
    ),
    AvatarPreset(
        id="arjun_2d",
        display_name="Arjun (2D Presenter)",
        description="Clear, energetic AI science & math presenter rendered locally in 2D.",
        recommended_voice_id="satvik",
        style={
            "skin": "#E6B48C",
            "skin_shadow": "#D19D74",
            "hair": "#1F2937",
            "hair_style": "short",
            "outfit": "#065F46",
            "outfit_accent": "#34D399",
            "collar": "#F8FAFC",
            "bg_top": "#ECFDF5",
            "bg_bottom": "#D1FAE5",
            "glasses": False,
        },
    ),
)

_PRESET_MAP = {p.id: p for p in DEFAULT_AVATAR_PRESETS}


def get_avatar_preset(avatar_id: str | None) -> AvatarPreset:
    if avatar_id and avatar_id in _PRESET_MAP:
        return _PRESET_MAP[avatar_id]
    return DEFAULT_AVATAR_PRESETS[0]


async def ensure_default_avatars(session: AsyncSession) -> list[AvatarConfiguration]:
    """Idempotently seed default 2D avatar configs in the database."""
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
