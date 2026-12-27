"""Google Gemini 3.8 TTS REST provider (primary: gemini-3.8-flash-tts,
fallback: gemini-3.8-flash-lite-tts).

Handles PCM->WAV wrapping and refuses to retry exhausted daily quotas.
"""
from __future__ import annotations

import asyncio
import base64
import re
from dataclasses import dataclass

import httpx

from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.tts.audio_validator import wrap_pcm_to_wav
from app.ai.tts.usage_guard import TTSQuotaExhaustedError
from app.core.config import settings

_RATE_RE = re.compile(r"rate=(\d+)")


@dataclass
class GeminiTTSResult:
    wav_bytes: bytes
    model: str
    voice_id: str
    sample_rate: int
    input_tokens: int = 0
    output_tokens: int = 0


def _parse_sample_rate(mime_type: str) -> int:
    match = _RATE_RE.search(mime_type or "")
    if match:
        return int(match.group(1))
    return 24000


def _is_daily_quota_error(response_text: str) -> bool:
    low = (response_text or "").lower()
    return any(
        marker in low
        for marker in (
            "perday",
            "per day",
            "daily",
            "quota exceeded for quota metric",
            "billing",
        )
    )


class GeminiTTSProvider:
    """Calls official Gemini ``v1beta`` ``generateContent`` with ``responseModalities: ["AUDIO"]``."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        primary_model: str | None = None,
        fallback_model: str | None = None,
        timeout: float = 60.0,
        max_transient_retries: int = 1,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self._base_url = (base_url or settings.GEMINI_BASE_URL).rstrip("/")
        self.primary_model = primary_model or settings.GEMINI_TTS_MODEL
        self.fallback_model = fallback_model or settings.GEMINI_TTS_FALLBACK_MODEL
        self._timeout = timeout
        self._max_retries = max_transient_retries

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def status_snapshot(self) -> dict:
        if not settings.GEMINI_TTS_ENABLED:
            status = "DISABLED"
        elif not self.is_configured:
            status = "NOT_CONFIGURED"
        elif settings.GEMINI_TTS_FREE_TIER_ONLY and not settings.GEMINI_TTS_FREE_TIER_CONFIRMED:
            status = "FREE_TIER_UNCONFIRMED"
        else:
            status = "READY"
        return {
            "provider": "gemini_tts",
            "status": status,
            "configured": self.is_configured,
            "enabled": settings.GEMINI_TTS_ENABLED,
            "primary_model": self.primary_model,
            "fallback_model": self.fallback_model,
            "free_tier_only": settings.GEMINI_TTS_FREE_TIER_ONLY,
            "free_tier_confirmed": settings.GEMINI_TTS_FREE_TIER_CONFIRMED,
            "auto_paid_fallback": settings.GEMINI_TTS_AUTO_PAID_FALLBACK,
            "limits": {
                "max_rpm": settings.GEMINI_TTS_MAX_RPM,
                "max_rpd": settings.GEMINI_TTS_MAX_RPD,
                "max_segment_chars": settings.GEMINI_TTS_MAX_SEGMENT_CHARS,
            },
        }

    async def synthesize(
        self,
        *,
        text: str,
        model: str,
        voice_id: str,
        style_hint: str = "",
    ) -> GeminiTTSResult:
        if not self.is_configured:
            raise ProviderNotConfiguredError(
                "gemini_tts",
                "GEMINI_API_KEY is not configured. Add it to .env to enable Gemini TTS.",
            )

        prompt_text = f"{style_hint}\n\n{text}".strip() if style_hint else text.strip()
        payload = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": voice_id},
                    }
                },
            },
        }
        url = f"{self._base_url}/models/{model}:generateContent"
        headers = {
            "x-goog-api-key": self._api_key or "",
            "Content-Type": "application/json",
        }

        last_err: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    res = await client.post(url, headers=headers, json=payload)

                if res.status_code == 429:
                    if _is_daily_quota_error(res.text):
                        raise TTSQuotaExhaustedError(
                            f"Gemini TTS daily quota exhausted for {model}. "
                            "Not retrying; wait for quota reset."
                        )
                    last_err = TTSQuotaExhaustedError(
                        f"Gemini TTS rate-limited (HTTP 429) for {model}."
                    )
                    if attempt >= self._max_retries:
                        raise last_err
                    await asyncio.sleep(2.0 * (attempt + 1))
                    continue

                res.raise_for_status()
                data = res.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    raise ProviderError("gemini_tts", f"No audio candidate returned by {model}.")
                parts = (candidates[0].get("content") or {}).get("parts") or []
                inline = next((p.get("inlineData") for p in parts if p.get("inlineData")), None)
                if not inline or not inline.get("data"):
                    raise ProviderError("gemini_tts", f"Missing inline audio payload from {model}.")

                raw_audio = base64.b64decode(inline["data"])
                mime = str(inline.get("mimeType") or "audio/L16;rate=24000")
                sample_rate = _parse_sample_rate(mime)
                wav_bytes = (
                    raw_audio
                    if raw_audio[:4] == b"RIFF"
                    else wrap_pcm_to_wav(raw_audio, sample_rate=sample_rate)
                )
                usage_meta = data.get("usageMetadata") or {}
                return GeminiTTSResult(
                    wav_bytes=wav_bytes,
                    model=model,
                    voice_id=voice_id,
                    sample_rate=sample_rate,
                    input_tokens=int(usage_meta.get("promptTokenCount") or 0),
                    output_tokens=int(usage_meta.get("candidatesTokenCount") or 0),
                )
            except (TTSQuotaExhaustedError, ProviderNotConfiguredError):
                raise
            except httpx.TimeoutException as exc:
                last_err = ProviderError("gemini_tts", f"TTS request timed out for {model}.")
                if attempt >= self._max_retries:
                    raise last_err from exc
            except httpx.HTTPStatusError as exc:
                raise ProviderError(
                    "gemini_tts",
                    f"Gemini TTS rejected request for {model} (HTTP {exc.response.status_code}).",
                    status_code=exc.response.status_code,
                ) from exc
            except httpx.RequestError as exc:
                last_err = ProviderError("gemini_tts", f"Network error calling {model}.")
                if attempt >= self._max_retries:
                    raise last_err from exc

        assert last_err is not None
        raise last_err
