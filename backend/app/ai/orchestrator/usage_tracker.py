"""Usage tracking & configurable budget protection for AI providers.

Estimates are clearly labeled as estimates (NOT exact provider billing).
Blocks new paid operations cleanly when configured budgets are exceeded.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base_provider import ProviderUsage, UsageBudgetExceededError
from app.core.config import settings
from app.db.models.teaching import AIUsageLog

# Approximate reference rates (USD per 1M tokens / per OCR page) for budgeting ONLY.
_ESTIMATED_RATES: dict[str, dict[str, float]] = {
    "nvidia": {"input_per_m": 0.50, "output_per_m": 1.50},
    "mistral": {
        "input_per_m": 0.20,
        "output_per_m": 0.60,
        "embed_per_m": 0.10,
        "ocr_per_page": 0.002,
    },
    "groq": {"input_per_m": 0.59, "output_per_m": 0.79},
}


def estimate_cost_usd(provider: str, usage: ProviderUsage) -> float:
    rates = _ESTIMATED_RATES.get(provider, {})
    cost = 0.0
    cost += (usage.input_tokens / 1_000_000.0) * rates.get("input_per_m", 0.0)
    cost += (usage.output_tokens / 1_000_000.0) * rates.get("output_per_m", 0.0)
    cost += (usage.embedding_tokens / 1_000_000.0) * rates.get("embed_per_m", 0.0)
    cost += usage.ocr_pages * rates.get("ocr_per_page", 0.0)
    return round(cost, 6)


class UsageTracker:
    """DB-backed usage tracker and pre-flight budget guard."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_daily_totals(self) -> dict[str, Any]:
        since = datetime.now(timezone.utc) - timedelta(days=1)
        result = await self.session.execute(
            select(
                func.coalesce(func.sum(AIUsageLog.request_count), 0),
                func.coalesce(func.sum(AIUsageLog.input_tokens), 0),
                func.coalesce(func.sum(AIUsageLog.output_tokens), 0),
                func.coalesce(func.sum(AIUsageLog.embedding_tokens), 0),
                func.coalesce(func.sum(AIUsageLog.ocr_pages), 0),
                func.coalesce(func.sum(AIUsageLog.estimated_cost_usd), 0.0),
            ).where(AIUsageLog.created_at >= since)
        )
        req_count, in_tok, out_tok, emb_tok, ocr_pages, est_cost = result.one()
        return {
            "window": "last_24_hours",
            "request_count": int(req_count),
            "input_tokens": int(in_tok),
            "output_tokens": int(out_tok),
            "embedding_tokens": int(emb_tok),
            "ocr_pages": int(ocr_pages),
            "estimated_cost_usd": round(float(est_cost), 6),
            "limits": {
                "max_daily_requests": settings.AI_MAX_DAILY_REQUESTS,
                "max_ocr_pages_per_doc": settings.AI_MAX_OCR_PAGES_PER_DOC,
                "max_estimated_daily_cost_usd": settings.AI_MAX_ESTIMATED_DAILY_COST_USD,
            },
            "is_estimate": True,
        }

    async def check_budget(self, ocr_pages_requested: int = 0) -> None:
        """Raise ``UsageBudgetExceededError`` before making a provider call if over budget."""
        totals = await self.get_daily_totals()
        if totals["request_count"] >= settings.AI_MAX_DAILY_REQUESTS:
            raise UsageBudgetExceededError(
                f"Daily AI request budget reached ({settings.AI_MAX_DAILY_REQUESTS})."
            )
        if totals["estimated_cost_usd"] >= settings.AI_MAX_ESTIMATED_DAILY_COST_USD:
            raise UsageBudgetExceededError(
                f"Estimated daily AI cost budget reached (${settings.AI_MAX_ESTIMATED_DAILY_COST_USD:.2f})."
            )
        if ocr_pages_requested > settings.AI_MAX_OCR_PAGES_PER_DOC:
            raise UsageBudgetExceededError(
                f"Document OCR request ({ocr_pages_requested} pages) exceeds per-document limit ({settings.AI_MAX_OCR_PAGES_PER_DOC})."
            )

    async def record(
        self,
        provider: str,
        model: str,
        task_type: str,
        usage: ProviderUsage | None = None,
        user_id: UUID | None = None,
        status: str = "success",
        error_code: str | None = None,
    ) -> AIUsageLog:
        u = usage or ProviderUsage()
        entry = AIUsageLog(
            user_id=user_id,
            provider=provider,
            model=model,
            task_type=task_type,
            input_tokens=u.input_tokens,
            output_tokens=u.output_tokens,
            embedding_tokens=u.embedding_tokens,
            ocr_pages=u.ocr_pages,
            request_count=1,
            estimated_cost_usd=estimate_cost_usd(provider, u),
            status=status,
            error_code=error_code,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
