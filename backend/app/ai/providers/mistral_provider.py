"""Mistral provider — Document OCR (mistral-ocr-4-1), Embeddings (mistral-embed 1024-d),
and Document Specialist Chat (mistral-small-latest).
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.ai.providers.base_provider import (
    BaseAIProvider,
    ProviderNotConfiguredError,
    ProviderResponse,
    ProviderUsage,
    execute_with_retry,
)
from app.core.config import settings


@dataclass
class OCRPageResult:
    page_number: int
    markdown: str
    tables: list[dict[str, Any]] = field(default_factory=list)
    figure_refs: list[str] = field(default_factory=list)


@dataclass
class OCRDocumentResult:
    pages: list[OCRPageResult]
    model: str
    usage: ProviderUsage = field(default_factory=ProviderUsage)


@dataclass
class EmbeddingResult:
    embeddings: list[list[float]]
    model: str
    dimension: int
    usage: ProviderUsage = field(default_factory=ProviderUsage)


class MistralProvider(BaseAIProvider):
    """Mistral specialist for document OCR, 1024-dim embeddings, and RAG support."""

    name = "mistral"

    def __init__(
        self,
        api_key: str | None = None,
        chat_api_key: str | None = None,
        base_url: str | None = None,
        chat_model: str | None = None,
        ocr_model: str | None = None,
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
        ocr_enabled: bool | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.MISTRAL_API_KEY
        self._chat_api_key = (
            chat_api_key
            if chat_api_key is not None
            else (settings.MISTRAL_CHAT_API_KEY or self._api_key)
        )
        self._base_url = (base_url or settings.MISTRAL_BASE_URL).rstrip("/")
        self._chat_model = chat_model or settings.MISTRAL_CHAT_MODEL
        self._ocr_model = ocr_model or settings.MISTRAL_OCR_MODEL
        self._embedding_model = embedding_model or settings.MISTRAL_EMBEDDING_MODEL
        self._embedding_dim = embedding_dim or settings.MISTRAL_EMBEDDING_DIM
        self._ocr_enabled = ocr_enabled if ocr_enabled is not None else settings.MISTRAL_OCR_ENABLED
        self._timeout = timeout if timeout is not None else settings.AI_REQUEST_TIMEOUT_SECONDS
        self._max_retries = max_retries if max_retries is not None else settings.AI_MAX_RETRIES

    @property
    def model(self) -> str:
        return self._chat_model

    @property
    def ocr_model(self) -> str:
        return self._ocr_model

    @property
    def embedding_model(self) -> str:
        return self._embedding_model

    @property
    def embedding_dim(self) -> int:
        return self._embedding_dim

    @property
    def ocr_enabled(self) -> bool:
        return self._ocr_enabled

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    @property
    def is_chat_configured(self) -> bool:
        return bool(self._chat_api_key)

    def health_status(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "model": self._chat_model,
            "ocr_model": self._ocr_model,
            "ocr_enabled": self._ocr_enabled,
            "embedding_model": self._embedding_model,
            "embedding_dim": self._embedding_dim,
            "configured": self.is_configured,
            "chat_configured": self.is_chat_configured,
            "status": "READY" if (self.is_configured or self.is_chat_configured) else "NOT_CONFIGURED",
        }

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> ProviderResponse:
        if not self.is_chat_configured:
            raise ProviderNotConfiguredError(
                self.name,
                "MISTRAL_CHAT_API_KEY / MISTRAL_API_KEY is not configured. Add it to .env to enable Mistral chat.",
            )

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self._chat_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._chat_api_key}",
            "Content-Type": "application/json",
        }

        async def _call() -> ProviderResponse:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                res = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                res.raise_for_status()
                data = res.json()
                text = data["choices"][0]["message"]["content"] or ""
                usage_raw = data.get("usage") or {}
                return ProviderResponse(
                    text=text,
                    model=self._chat_model,
                    provider=self.name,
                    usage=ProviderUsage(
                        input_tokens=int(usage_raw.get("prompt_tokens") or 0),
                        output_tokens=int(usage_raw.get("completion_tokens") or 0),
                    ),
                )

        return await execute_with_retry(self.name, _call, max_retries=self._max_retries)

    async def embed_texts(self, texts: list[str], batch_size: int = 32) -> EmbeddingResult:
        """Generate 1024-dim embeddings with ``mistral-embed`` in batches."""
        if not texts:
            return EmbeddingResult(
                embeddings=[], model=self._embedding_model, dimension=self._embedding_dim
            )
        if not self.is_configured:
            raise ProviderNotConfiguredError(
                self.name,
                "MISTRAL_API_KEY is not configured. Add it to .env to generate embeddings.",
            )

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        all_vectors: list[list[float]] = []
        total_tokens = 0

        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            payload = {"model": self._embedding_model, "input": batch}

            async def _call(batch_payload: dict[str, Any] = payload) -> dict[str, Any]:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    res = await client.post(
                        f"{self._base_url}/embeddings",
                        headers=headers,
                        json=batch_payload,
                    )
                    res.raise_for_status()
                    return dict(res.json())

            data = await execute_with_retry(self.name, _call, max_retries=self._max_retries)
            items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
            for item in items:
                vec = list(item["embedding"])
                if len(vec) != self._embedding_dim:
                    raise ValueError(
                        f"Embedding dimension mismatch: expected {self._embedding_dim}, got {len(vec)}."
                    )
                all_vectors.append(vec)
            total_tokens += int((data.get("usage") or {}).get("total_tokens") or 0)

        return EmbeddingResult(
            embeddings=all_vectors,
            model=self._embedding_model,
            dimension=self._embedding_dim,
            usage=ProviderUsage(embedding_tokens=total_tokens),
        )

    async def ocr_document(
        self, file_bytes: bytes, mime_type: str
    ) -> OCRDocumentResult:
        """Invoke Mistral OCR 4.1 ONLY when explicitly enabled and configured."""
        if not self._ocr_enabled:
            raise ProviderNotConfiguredError(
                self.name,
                "Mistral OCR is disabled (MISTRAL_OCR_ENABLED=false). Enable explicitly to process scanned content.",
            )
        if not self.is_configured:
            raise ProviderNotConfiguredError(
                self.name,
                "MISTRAL_API_KEY is not configured. Add it to .env to enable Mistral OCR 4.1.",
            )

        encoded = base64.b64encode(file_bytes).decode("ascii")
        doc_payload: dict[str, Any]
        if mime_type.startswith("image/"):
            doc_payload = {"type": "image_url", "image_url": f"data:{mime_type};base64,{encoded}"}
        else:
            doc_payload = {
                "type": "document_url",
                "document_url": f"data:{mime_type};base64,{encoded}",
            }

        payload = {
            "model": self._ocr_model,
            "document": doc_payload,
            "include_image_base64": False,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        async def _call() -> dict[str, Any]:
            async with httpx.AsyncClient(timeout=max(self._timeout, 120.0)) as client:
                res = await client.post(
                    f"{self._base_url}/ocr",
                    headers=headers,
                    json=payload,
                )
                res.raise_for_status()
                return dict(res.json())

        data = await execute_with_retry(self.name, _call, max_retries=self._max_retries)
        pages_out: list[OCRPageResult] = []
        for idx, p in enumerate(data.get("pages", []), start=1):
            images = p.get("images") or []
            refs = [str(img.get("id") or f"fig_{idx}_{i}") for i, img in enumerate(images, start=1)]
            tables = p.get("tables") or []
            pages_out.append(
                OCRPageResult(
                    page_number=int(p.get("index", idx - 1)) + 1,
                    markdown=str(p.get("markdown") or ""),
                    tables=list(tables),
                    figure_refs=refs,
                )
            )

        pages_processed = int((data.get("usage_info") or {}).get("pages_processed") or len(pages_out))
        return OCRDocumentResult(
            pages=pages_out,
            model=self._ocr_model,
            usage=ProviderUsage(ocr_pages=pages_processed),
        )
