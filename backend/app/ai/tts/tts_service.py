"""Centralized local TTS orchestration service (Mithi v1 Edge, zero external APIs):
cache -> split narration cleanly -> synthesize locally -> validate ->
store in storage root -> build viseme lip-sync timeline.
"""
from __future__ import annotations

import io
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.avatar.lipsync import build_viseme_timeline
from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.tts.audio_cache import AudioCache, compute_tts_cache_key
from app.ai.tts.audio_validator import validate_wav_bytes
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider
from app.ai.tts.speech_segmenter import split_narration_for_tts
from app.ai.tts.text_normalizer import TTS_NORMALIZATION_VERSION, normalize_text_for_tts
from app.ai.tts.voice_registry import validate_voice_for_language
from app.ai.video.ffmpeg_utils import concat_wav_bytes
from app.core.config import settings
from app.db.models.media import AudioAsset
from app.services.storage.factory import get_storage_service
from app.services.storage.interface import StorageService
from app.services.storage.paths import build_generated_key


class TTSService:
    def __init__(
        self,
        session: AsyncSession,
        provider: MithiLocalTTSProvider | None = None,
        storage: StorageService | None = None,
    ) -> None:
        self.session = session
        self.provider = provider or MithiLocalTTSProvider()
        self.storage = storage or get_storage_service()
        self.cache = AudioCache(session, self.storage)

    async def synthesize_segment(
        self,
        *,
        user_id: UUID,
        text: str,
        language: str = "en",
        voice_id: str | None = None,
        lesson_id: UUID | None = None,
        use_cache: bool = True,
    ) -> AudioAsset:
        voice = validate_voice_for_language(voice_id, language=language)
        tts_text = normalize_text_for_tts(text, language=language)
        cache_key = compute_tts_cache_key(
            text=tts_text or text,
            language=language,
            voice_id=voice.voice_id,
            model=self.provider.primary_model,
            norm_version=TTS_NORMALIZATION_VERSION,
        )

        if use_cache:
            cached = await self.cache.find_cached(cache_key, user_id)
            if cached is not None:
                return cached

        if not self.provider.is_available:
            raise ProviderNotConfiguredError(
                "local_tts",
                f"Local voice model '{self.provider.primary_model}' is not installed. "
                "Run scripts/download_models.py to download local voice weights.",
            )

        pieces = split_narration_for_tts(tts_text, max_chars=settings.TTS_MAX_SEGMENT_CHARS)
        if not pieces:
            raise ValueError("Narration text is empty.")

        wav_chunks: list[bytes] = []
        sample_rate = 24000

        for piece in pieces:
            try:
                result = await self.provider.synthesize(
                    text=piece,
                    language=language,
                    voice_id=voice.voice_id,
                )
            except FileNotFoundError as exc:
                raise ProviderNotConfiguredError("local_tts", str(exc)) from exc
            except ValueError:
                raise
            except Exception as exc:
                raise ProviderError("local_tts", f"Local speech synthesis failed: {exc}") from exc
            wav_chunks.append(result.wav_bytes)
            sample_rate = result.sample_rate

        combined_wav = wav_chunks[0] if len(wav_chunks) == 1 else concat_wav_bytes(wav_chunks)
        validation = validate_wav_bytes(combined_wav, narration_text=text)
        if not validation.valid:
            raise ProviderError("local_tts", f"Audio validation failed: {validation.error}")

        _, storage_key = build_generated_key("audio", user_id, ".wav")
        await self.storage.upload_file(storage_key, io.BytesIO(combined_wav), "audio/wav")

        timeline, lipsync_method = build_viseme_timeline(combined_wav, text=text)

        asset = AudioAsset(
            user_id=user_id,
            lesson_id=lesson_id,
            storage_key=storage_key,
            cache_key=cache_key,
            provider="local",
            model=self.provider.primary_model,
            voice_id=voice.voice_id,
            language=language,
            mime_type="audio/wav",
            file_size=len(combined_wav),
            duration_sec=validation.duration_sec,
            sample_rate=sample_rate,
            is_cached=False,
            lipsync_method=lipsync_method,
            viseme_timeline_json=timeline,
            status="ready",
        )
        self.session.add(asset)
        await self.session.flush()
        await self.session.refresh(asset)
        return asset
