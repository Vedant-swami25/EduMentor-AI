"""Stable SHA-256 cache lookup for generated narration audio."""
from __future__ import annotations

import hashlib
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.media import AudioAsset
from app.services.storage.interface import StorageService


def compute_tts_cache_key(
    text: str,
    language: str,
    voice_id: str,
    model: str,
    style_hint: str = "",
    norm_version: str = "",
) -> str:
    """Build deterministic cache key without storing raw student text in keys."""
    normalized = " ".join((text or "").lower().split())
    payload = (
        f"{model}|{norm_version}|{voice_id}|{language.lower().strip()}|"
        f"{style_hint.strip()}|{normalized}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AudioCache:
    def __init__(self, session: AsyncSession, storage: StorageService) -> None:
        self.session = session
        self.storage = storage

    async def find_cached(
        self, cache_key: str, user_id: UUID
    ) -> AudioAsset | None:
        """Return existing valid audio asset owned by the user whose file exists on disk."""
        result = await self.session.execute(
            select(AudioAsset)
            .where(
                AudioAsset.cache_key == cache_key,
                AudioAsset.user_id == user_id,
                AudioAsset.status == "ready",
            )
            .order_by(AudioAsset.created_at.desc())
            .limit(1)
        )
        asset = result.scalar_one_or_none()
        if asset is None:
            return None
        if not await self.storage.file_exists(asset.storage_key):
            return None
        return asset
