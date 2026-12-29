"""Local self-hosted Mithi v1 Edge TTS provider (zero external API calls).

Loads weights strictly from ``<MODEL_CACHE_DIR>/tts/mithi-v1-edge`` (Apache-2.0,
~44 MB) using PyTorch CPU/optional CUDA. Never downloads silently at runtime.
"""
from __future__ import annotations

import importlib.util
import io
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("mithi_tts_provider")

SUPPORTED_MITHI_LANGS: frozenset[str] = frozenset(
    {"hi", "en", "bn", "gu", "kn", "ml", "mr", "or", "pa", "ta", "te"}
)

MITHI_VOICES: frozenset[str] = frozenset(
    {
        "satvik",
        "anirban",
        "nakul",
        "vasant",
        "siddhant",
        "charvi",
        "ahana",
        "vaidehi",
        "malini",
        "jahnavi",
    }
)

_REQUIRED_FILES: tuple[str, ...] = (
    "config.json",
    "decoder.safetensors",
    "writer.safetensors",
    "voices.safetensors",
    "indic_encoder/config.json",
    "indic_encoder/model.safetensors",
    "indic_encoder/old2new.npy",
    "indic_encoder/spiece.model",
    "run.py",
)

_MODEL_LOCK = threading.Lock()
_CACHED_INSTANCE: Any = None
_CACHED_PATH: str | None = None
_CACHED_DEVICE: str | None = None


@dataclass
class LocalTTSResult:
    wav_bytes: bytes
    model: str
    voice_id: str
    language: str
    sample_rate: int
    duration_sec: float
    latency_ms: float
    device: str


def _resolve_model_dir() -> Path:
    return Path(settings.MODEL_CACHE_DIR) / "tts" / "mithi-v1-edge"


def _resolve_device(requested: str) -> str:
    req = (requested or "cpu").lower().strip()
    if req == "cuda":
        try:
            import torch

            if torch.cuda.is_available():
                return "cuda"
        except Exception:
            pass
        logger.warning("mithi_cuda_unavailable_fallback_cpu")
    return "cpu"


def _load_mithi_engine(model_dir: Path, device: str, threads: int) -> Any:
    global _CACHED_INSTANCE, _CACHED_PATH, _CACHED_DEVICE

    resolved_dir = str(model_dir.resolve())
    with _MODEL_LOCK:
        if (
            _CACHED_INSTANCE is not None
            and _CACHED_PATH == resolved_dir
            and _CACHED_DEVICE == device
        ):
            return _CACHED_INSTANCE

        import torch

        if device == "cpu":
            torch.set_num_threads(max(1, threads))

        run_py = model_dir / "run.py"
        if not run_py.is_file():
            raise FileNotFoundError(
                f"Mithi v1 Edge weights missing at {model_dir}. Run scripts/download_models.py."
            )

        # Ensure offline HF lookup once files are downloaded locally
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

        spec = importlib.util.spec_from_file_location("mithi_edge_runner", str(run_py))
        if spec is None or spec.loader is None:
            raise RuntimeError("Could not load Mithi v1 Edge runner module.")
        mod = importlib.util.module_from_spec(spec)
        if str(model_dir) not in sys.path:
            sys.path.insert(0, str(model_dir))
        spec.loader.exec_module(mod)

        instance = mod.Mithi(device=device)
        _CACHED_INSTANCE = instance
        _CACHED_PATH = resolved_dir
        _CACHED_DEVICE = device
        logger.info("mithi_tts_loaded", model_dir=resolved_dir, device=device, threads=threads)
        return instance


def warmup_mithi_engine(
    model_dir: Path | None = None,
    device: str | None = None,
    threads: int | None = None,
) -> bool:
    """Pre-load the Mithi v1 Edge singleton so the first video skips cold init."""
    target_dir = model_dir or _resolve_model_dir()
    if not (target_dir / "run.py").is_file():
        return False
    resolved_dev = _resolve_device(device or settings.TTS_DEVICE)
    _load_mithi_engine(target_dir, resolved_dev, threads if threads is not None else settings.TTS_THREADS)
    return True


def normalize_lang_for_mithi(language: str) -> str:
    low = (language or "en").lower().strip()
    if low == "hinglish":
        # Hinglish Hindi words are normalized to Devanagari before synthesis so
        # Mithi's Hindi frontend routes them to espeak-ng hi while keeping English
        # academic terms in Latin script for English G2P.
        return "hi"
    if low in SUPPORTED_MITHI_LANGS:
        return low
    return "en"


class MithiLocalTTSProvider:
    """Self-hosted Mithi v1 Edge TTS provider (100% local, zero cloud APIs)."""

    name = "local_mithi"

    def __init__(
        self,
        model_dir: Path | None = None,
        device: str | None = None,
        threads: int | None = None,
    ) -> None:
        self._model_dir = model_dir or _resolve_model_dir()
        self._requested_device = device or settings.TTS_DEVICE
        self._threads = threads if threads is not None else settings.TTS_THREADS
        self.primary_model = settings.TTS_MODEL

    @property
    def model_dir(self) -> Path:
        return self._model_dir

    @property
    def is_available(self) -> bool:
        return all(
            (self._model_dir / rel).is_file() and (self._model_dir / rel).stat().st_size > 0
            for rel in _REQUIRED_FILES
        )

    @property
    def is_configured(self) -> bool:
        return self.is_available

    def status_snapshot(self) -> dict[str, Any]:
        avail = self.is_available
        missing = [
            rel
            for rel in _REQUIRED_FILES
            if not ((self._model_dir / rel).is_file() and (self._model_dir / rel).stat().st_size > 0)
        ]
        return {
            "provider": "local",
            "status": "READY" if avail else "NOT_CONFIGURED",
            "configured": avail,
            "enabled": True,
            "primary_model": self.primary_model,
            "device": _resolve_device(self._requested_device),
            "languages": sorted(SUPPORTED_MITHI_LANGS),
            "voices_count": len(MITHI_VOICES),
            "local_inference": True,
            "missing_files": missing,
            "limits": {
                "max_segment_chars": settings.TTS_MAX_SEGMENT_CHARS,
            },
        }

    def synthesize_sync(
        self,
        *,
        text: str,
        language: str = "en",
        voice_id: str | None = None,
    ) -> LocalTTSResult:
        clean = (text or "").strip()
        if not clean:
            raise ValueError("Cannot synthesize empty text.")
        if not self.is_available:
            raise FileNotFoundError(
                f"Local TTS model '{self.primary_model}' is missing at {self._model_dir}. "
                "Run scripts/download_models.py."
            )

        from app.ai.tts.voice_registry import get_default_voice_for_language

        lang_code = normalize_lang_for_mithi(language)
        default_for_lang = get_default_voice_for_language(language)
        voice = (voice_id or default_for_lang).lower().strip()
        if voice not in MITHI_VOICES:
            voice = default_for_lang if default_for_lang in MITHI_VOICES else "charvi"

        device = _resolve_device(self._requested_device)
        engine = _load_mithi_engine(self._model_dir, device=device, threads=self._threads)

        started = time.perf_counter()
        audio = engine.synthesize(clean, lang=lang_code, voice=voice)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)

        if hasattr(audio, "detach"):
            audio_np = audio.detach().cpu().numpy().astype(np.float32)
        else:
            audio_np = np.asarray(audio, dtype=np.float32)
        audio_np = np.squeeze(audio_np)
        if audio_np.size == 0:
            raise RuntimeError("Mithi v1 Edge produced empty audio output.")

        sr = 24000
        buf = io.BytesIO()
        sf.write(buf, audio_np, sr, format="WAV", subtype="PCM_16")
        wav_bytes = buf.getvalue()
        dur = round(float(audio_np.shape[0]) / float(sr), 3)

        logger.info(
            "mithi_tts_synthesized",
            lang=lang_code,
            voice=voice,
            duration_sec=dur,
            latency_ms=elapsed_ms,
            device=device,
        )
        return LocalTTSResult(
            wav_bytes=wav_bytes,
            model=self.primary_model,
            voice_id=voice,
            language=lang_code,
            sample_rate=sr,
            duration_sec=dur,
            latency_ms=elapsed_ms,
            device=device,
        )

    async def synthesize(
        self,
        *,
        text: str,
        language: str = "en",
        voice_id: str | None = None,
    ) -> LocalTTSResult:
        import asyncio

        return await asyncio.to_thread(
            self.synthesize_sync,
            text=text,
            language=language,
            voice_id=voice_id,
        )
