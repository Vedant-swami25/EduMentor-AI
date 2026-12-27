"""Strict Gemini TTS Free-Tier Guard & per-model usage tracking.

Never assumes a model is free or enables billing automatically.
Because Google's billing tier cannot be queried reliably from an API key alone,
live outbound requests are BLOCKED when ``GEMINI_TTS_FREE_TIER_ONLY=true`` unless
the owner explicitly sets ``GEMINI_TTS_FREE_TIER_CONFIRMED=true``.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.media import TTSUsageRecord


class TTSQuotaExhaustedError(RuntimeError):
    """Raised when per-minute/daily safety limits or API free quota are exhausted."""


class TTSFreeTierUnconfirmedError(RuntimeError):
    """Raised when free-tier-only mode is active but billing tier isn't confirmed."""


# Reference published pricing (USD per 1M tokens) for budget estimation ONLY.
# Through Dec 31, 2026 rates verified from ai.google.dev.
_REFERENCE_RATES: dict[str, dict[str, float]] = {
    "gemini-3.8-flash-tts": {"input_per_m": 0.50, "output_per_m": 9.00},
    "gemini-3.8-flash-lite-tts": {"input_per_m": 0.50, "output_per_m": 6.00},
}


def estimate_tts_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    rates = _REFERENCE_RATES.get(model, {"input_per_m": 1.00, "output_per_m": 18.00})
    return round(
        (input_tokens / 1_000_000.0) * rates["input_per_m"]
        + (output_tokens / 1_000_000.0) * rates["output_per_m"],
        6,
    )


class TTSUsageGuard:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_model_counts(self, model: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        minute_ago = now - timedelta(minutes=1)
        day_ago = now - timedelta(days=1)

        rpm_res = await self.session.execute(
            select(func.count(TTSUsageRecord.id)).where(
                TTSUsageRecord.model == model,
                TTSUsageRecord.cache_hit.is_(False),
                TTSUsageRecord.created_at >= minute_ago,
            )
        )
        rpd_res = await self.session.execute(
            select(func.count(TTSUsageRecord.id)).where(
                TTSUsageRecord.model == model,
                TTSUsageRecord.cache_hit.is_(False),
                TTSUsageRecord.created_at >= day_ago,
            )
        )
        dur_res = await self.session.execute(
            select(func.coalesce(func.sum(TTSUsageRecord.audio_duration_sec), 0.0)).where(
                TTSUsageRecord.model == model,
                TTSUsageRecord.cache_hit.is_(False),
                TTSUsageRecord.created_at >= day_ago,
            )
        )
        return {
            "model": model,
            "requests_last_minute": int(rpm_res.scalar_one()),
            "requests_last_24h": int(rpd_res.scalar_one()),
            "audio_seconds_last_24h": round(float(dur_res.scalar_one()), 2),
            "limit_rpm": settings.GEMINI_TTS_MAX_RPM,
            "limit_rpd": settings.GEMINI_TTS_MAX_RPD,
        }

    async def assert_allowed(self, model: str) -> None:
        """Enforce all free-tier & safety quota rules before making any HTTP call."""
        if not settings.GEMINI_TTS_ENABLED:
            raise TTSFreeTierUnconfirmedError(
                "Gemini TTS is disabled (GEMINI_TTS_ENABLED=false)."
            )
        if settings.GEMINI_TTS_FREE_TIER_ONLY and not settings.GEMINI_TTS_FREE_TIER_CONFIRMED:
            raise TTSFreeTierUnconfirmedError(
                "Free-tier-only protection is active, but the Google AI Studio billing tier "
                "has not been confirmed. Verify no paid billing is attached, then set "
                "GEMINI_TTS_FREE_TIER_CONFIRMED=true in .env."
            )
        counts = await self.get_model_counts(model)
        if counts["requests_last_minute"] >= settings.GEMINI_TTS_MAX_RPM:
            raise TTSQuotaExhaustedError(
                f"Gemini TTS safety RPM limit reached for {model} ({settings.GEMINI_TTS_MAX_RPM}/min). "
                "Retry after a minute."
            )
        if counts["requests_last_24h"] >= settings.GEMINI_TTS_MAX_RPD:
            raise TTSQuotaExhaustedError(
                f"Gemini TTS safety daily limit reached for {model} ({settings.GEMINI_TTS_MAX_RPD}/day). "
                "Retry after quota reset."
            )

    async def get_summary(self) -> dict[str, Any]:
        day_ago = datetime.now(timezone.utc) - timedelta(days=1)
        res = await self.session.execute(
            select(
                func.count(TTSUsageRecord.id),
                func.coalesce(func.sum(TTSUsageRecord.audio_duration_sec), 0.0),
                func.coalesce(func.sum(TTSUsageRecord.input_tokens), 0),
                func.coalesce(func.sum(TTSUsageRecord.output_tokens), 0),
                func.coalesce(func.sum(TTSUsageRecord.estimated_cost_usd), 0.0),
            ).where(TTSUsageRecord.created_at >= day_ago)
        )
        total, dur, in_tok, out_tok, est_cost = res.one()

        cache_res = await self.session.execute(
            select(func.count(TTSUsageRecord.id)).where(
                TTSUsageRecord.created_at >= day_ago,
                TTSUsageRecord.cache_hit.is_(True),
            )
        )
        fail_res = await self.session.execute(
            select(func.count(TTSUsageRecord.id)).where(
                TTSUsageRecord.created_at >= day_ago,
                TTSUsageRecord.status != "success",
            )
        )
        primary_counts = await self.get_model_counts(settings.GEMINI_TTS_MODEL)
        fallback_counts = await self.get_model_counts(settings.GEMINI_TTS_FALLBACK_MODEL)

        return {
            "window": "last_24_hours",
            "total_records": int(total),
            "cache_hits": int(cache_res.scalar_one()),
            "failures": int(fail_res.scalar_one()),
            "audio_duration_sec": round(float(dur), 2),
            "input_tokens": int(in_tok),
            "output_tokens": int(out_tok),
            "estimated_reference_cost_usd": round(float(est_cost), 6),
            "free_tier_only": settings.GEMINI_TTS_FREE_TIER_ONLY,
            "free_tier_confirmed": settings.GEMINI_TTS_FREE_TIER_CONFIRMED,
            "auto_paid_fallback": settings.GEMINI_TTS_AUTO_PAID_FALLBACK,
            "models": {
                "primary": primary_counts,
                "fallback": fallback_counts,
            },
            "note": "Reference cost is an estimate only; free-tier usage is not billed when confirmed.",
        }

    async def record(
        self,
        *,
        model: str,
        voice_id: str,
        language: str,
        input_chars: int,
        input_tokens: int = 0,
        output_tokens: int = 0,
        audio_duration_sec: float = 0.0,
        cache_hit: bool = False,
        status: str = "success",
        error_code: str | None = None,
        user_id: UUID | None = None,
    ) -> TTSUsageRecord:
        entry = TTSUsageRecord(
            user_id=user_id,
            provider="gemini",
            model=model,
            voice_id=voice_id,
            language=language,
            input_chars=input_chars,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            audio_duration_sec=audio_duration_sec,
            cache_hit=cache_hit,
            estimated_cost_usd=0.0
            if cache_hit
            else estimate_tts_cost_usd(model, input_tokens, output_tokens),
            status=status,
            error_code=error_code,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
