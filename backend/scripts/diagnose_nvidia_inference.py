"""Safe one-shot diagnostic for NVIDIA Nemotron 3 Ultra 550B A55B actual inference.

Usage (from backend/):
    python scripts/diagnose_nvidia_inference.py

Guarantees:
- Keeps locked model ``nvidia/nemotron-3-ultra-550b-a55b`` unchanged.
- Never prints API keys or raw account IDs.
- Sends AT MOST ONE inference request (zero retries on failure).
- Verifies BOTH model listing AND actual ``/chat/completions`` inference.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import httpx  # noqa: E402

from app.ai.providers.base_provider import (  # noqa: E402
    ProviderError,
    sanitize_error_detail,
)
from app.ai.providers.nvidia_provider import NvidiaProvider  # noqa: E402
from app.core.config import LOCKED_PRIMARY_MODEL, settings  # noqa: E402


def classify_failure(status_code: int | None, internal_detail: str | None) -> str:
    detail_low = (internal_detail or "").lower()
    if status_code in (401, 403):
        return "AUTH_OR_PERMISSION_ERROR"
    if status_code == 404:
        if "not found for account" in detail_low or "function" in detail_low:
            return "ACCOUNT_ENTITLEMENT_OR_INVOCATION_ACCESS"
        return "ENDPOINT_OR_MODEL_NOT_FOUND"
    if status_code == 429:
        return "RATE_LIMIT_OR_QUOTA"
    if status_code is not None and status_code >= 500:
        return "UPSTREAM_SERVER_ERROR"
    return "UNKNOWN_ERROR"


async def main() -> int:
    model = settings.NVIDIA_MODEL or LOCKED_PRIMARY_MODEL
    base_url = settings.NVIDIA_BASE_URL.rstrip("/")
    api_key = settings.NVIDIA_API_KEY or ""

    print("=== NVIDIA Nemotron 3 Ultra Inference Diagnostic ===")
    print(f"Base URL:       {base_url}")
    print(f"Endpoint:       {base_url}/chat/completions")
    print(f"Model (locked): {model}")
    print(f"API Key set:    {bool(api_key)}")
    print(f"Matches lock:   {model == LOCKED_PRIMARY_MODEL}")

    if not api_key:
        print("Result: NOT_CONFIGURED (no outbound request sent)")
        return 2

    # 1. Model catalog listing check (does NOT prove inference access)
    listed = False
    async with httpx.AsyncClient(timeout=20.0) as client:
        res = await client.get(
            f"{base_url}/models",
            headers={"Authorization": f"Bearer {api_key}"},
        )
        print(f"GET /models:    HTTP {res.status_code}")
        if res.status_code == 200:
            ids = {m.get("id") for m in res.json().get("data", [])}
            listed = model in ids
            print(f"Model listed:   {listed}")
        else:
            print(f"List detail:    {sanitize_error_detail(res.text)}")

    # 2. Single inference check (max_retries=0 — never repeatedly retry!)
    provider = NvidiaProvider(max_retries=0, timeout=30.0)
    try:
        out = await provider.generate(
            prompt="Reply with the single word: OK",
            temperature=0.0,
            max_tokens=16,
            json_mode=False,
        )
        print("Inference:      PASS")
        print(f"Returned text:  {out.text.strip()[:80]!r}")
        print(f"Tokens used:    in={out.usage.input_tokens}, out={out.usage.output_tokens}")
        return 0
    except ProviderError as exc:
        classification = classify_failure(exc.status_code, exc.internal_detail)
        print(f"Inference:      FAIL (HTTP {exc.status_code})")
        print(f"Classification: {classification}")
        print(f"Sanitized body: {exc.internal_detail or '<empty>'}")
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
