"""Centralized Gemini TTS orchestration service:
cache -> free-tier & quota check -> primary (gemini-3.8-flash-tts) ->
independent free-tier fallback (gemini-3.8-flash-lite-tts) -> validate ->
store on D:\\EduMentorAI\\generated\\audio\\ -> build viseme lip-sync timeline.
"""
from __future__ import annotations

import io
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.avatar.lipsync import build_viseme_timeline
from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.tts.audio_cache import AudioCache, compute_tts_cache_key
from app.ai.tts.audio_validator import validate_wav_bytes
from app.ai.tts.gemini_tts_provider import GeminiTTSProvider
from app.ai.tts.speech_segmenter import split_narration_for_tts
from app.ai.tts.usage_guard import (
    TTSFreeTierUnconfirmedError,
    TTSQuotaExhaustedError,
    TTSUsageGuard,
)
from app.ai.tts.voice_registry import get_voice
from app.ai.video.ffmpeg_utils import concat_wav_bytes
from app.db.models.media import AudioAsset
from app.services.storage.factory import get_storage_service
from app.services.storage.interface import StorageService
from app.services.storage.paths import build_generated_key


class TTSService:
    def __init__(
        self,
        session: AsyncSession,
        provider: GeminiTTSProvider | None = None,
        storage: StorageService | None = None,
    ) -> None:
        self.session = session
        self.provider = provider or GeminiTTSProvider()
        self.storage = storage or get_storage_service()
        self.cache = AudioCache(session, self.storage)
        self.guard = TTSUsageGuard(session)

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
        voice = get_voice(voice_id or "Kore")
        style_hint = self._build_style_hint(voice.style_hint, language)
        cache_key = compute_tts_cache_key(
            text=text,
            language=language,
            voice_id=voice.voice_id,
            model=self.provider.primary_model,
            style_hint=style_hint,
        )

        if use_cache:
            cached = await self.cache.find_cached(cache_key, user_id)
            if cached is not None:
                await self.guard.record(
                    model=cached.model,
                    voice_id=voice.voice_id,
                    language=language,
                    input_chars=len(text),
                    audio_duration_sec=cached.duration_sec,
                    cache_hit=True,
                    status="success",
                    user_id=user_id,
                )
                return cached

        # Segment long text cleanly before calling Gemini TTS
        pieces = split_narration_for_tts(text)
        if not pieces:
            raise ValueError("Narration text is empty.")

        wav_chunks: list[bytes] = []
        total_in_tok = 0
        total_out_tok = 0
        model_used = self.provider.primary_model
        sample_rate = 24000

        for piece in pieces:
            result, used_model = await self._call_with_safe_fallback(
                text=piece,
                voice_id=voice.voice_id,
                language=language,
                style_hint=style_hint,
                user_id=user_id,
            )
            wav_chunks.append(result.wav_bytes)
            total_in_tok += result.input_tokens
            total_out_tok += result.output_tokens
            model_used = used_model
            sample_rate = result.sample_rate

        combined_wav = wav_chunks[0] if len(wav_chunks) == 1 else concat_wav_bytes(wav_chunks)
        validation = validate_wav_bytes(combined_wav, narration_text=text)
        if not validation.valid:
            raise ProviderError("gemini_tts", f"Audio validation failed: {validation.error}")

        _, storage_key = build_generated_key("audio", user_id, ".wav")
        await self.storage.upload_file(storage_key, io.BytesIO(combined_wav), "audio/wav")

        timeline, lipsync_method = build_viseme_timeline(combined_wav, text=text)

        asset = AudioAsset(
            user_id=user_id,
            lesson_id=lesson_id,
            storage_key=storage_key,
            cache_key=cache_key,
            provider="gemini",
            model=model_used,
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

    async def _call_with_safe_fallback(
        self,
        *,
        text: str,
        voice_id: str,
        language: str,
        style_hint: str,
        user_id: UUID,
    ):
        models_to_try = [self.provider.primary_model]
        if (
            self.provider.fallback_model
            and self.provider.fallback_model != self.provider.primary_model
        ):
            models_to_try.append(self.provider.fallback_model)

        last_exc: Exception | None = None
        for model in models_to_try:
            try:
                await self.guard.assert_allowed(model)
            except (TTSFreeTierUnconfirmedError, TTSQuotaExhaustedError) as exc:
                last_exc = exc
                # If billing isn't confirmed at all, stop immediately (never try fallback)
                if isinstance(exc, TTSFreeTierUnconfirmedError):
                    raise
                # For quota exhaustion on primary, independently check fallback's quota
                continue

            try:
                res = await self.provider.synthesize(
                    text=text, model=model, voice_id=voice_id, style_hint=style_hint
                )
                validation = validate_wav_bytes(res.wav_bytes, narration_text=text)
                await self.guard.record(
                    model=model,
                    voice_id=voice_id,
                    language=language,
                    input_chars=len(text),
                    input_tokens=res.input_tokens,
                    output_tokens=res.output_tokens,
                    audio_duration_sec=validation.duration_sec,
                    cache_hit=False,
                    status="success",
                    user_id=user_id,
                )
                return res, model
            except ProviderNotConfiguredError as exc:
                await self.guard.record(
                    model=model,
                    voice_id=voice_id,
                    language=language,
                    input_chars=len(text),
                    status="failed",
                    error_code="NOT_CONFIGURED",
                    user_id=user_id,
                )
                raise exc
            except (TTSQuotaExhaustedError, ProviderError) as exc:
                await self.guard.record(
                    model=model,
                    voice_id=voice_id,
                    language=language,
                    input_chars=len(text),
                    status="failed",
                    error_code=type(exc).__name__.upper(),
                    user_id=user_id,
                )
                last_exc = exc
                continue

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _build_style_hint(base_hint: str, language: str) -> str:
        lang_note = {
            "en": "Speak in clear natural English.",
            "hi": "Speak in clear natural Hindi (keep scientific/technical terms crisp).",
            "hinglish": "Speak in natural Hinglish (warm Hindi-English mix used by great Indian teachers).",
        }.get(language.lower(), "Speak clearly and naturally.")
        return f"{base_hint} {lang_note}".strip()
