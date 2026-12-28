"""Local self-hosted Whisper Small STT via faster-whisper (INT8 CPU baseline, optional CUDA).

- Zero external STT API calls; student microphone audio stays strictly local.
- Loads strictly from ``<MODEL_CACHE_DIR>/stt/whisper-small`` (``local_files_only=True``).
- Handles WAV, WebM, OGG, MP3, and M4A via PyAV/FFmpeg decoding.
- Rejects empty, corrupt, silent, or oversized recordings cleanly.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from app.ai.video.ffmpeg_utils import resolve_ffmpeg_exe
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("whisper_stt_provider")

_REQUIRED_FILES: tuple[str, ...] = (
    "config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.txt",
)

_MODEL_LOCK = threading.Lock()
_CACHED_MODEL: Any = None
_CACHED_KEY: tuple[str, str, str] | None = None


@dataclass
class STTResult:
    text: str
    language: str
    language_probability: float
    duration_sec: float
    latency_ms: float
    model: str
    device: str
    compute_type: str
    is_silent: bool = False
    segments: list[dict[str, Any]] = field(default_factory=list)


def _resolve_model_dir() -> Path:
    return Path(settings.MODEL_CACHE_DIR) / "stt" / "whisper-small"


def _resolve_device_and_compute(requested_device: str, requested_compute: str) -> tuple[str, str]:
    dev = (requested_device or "cpu").lower().strip()
    comp = (requested_compute or "int8").lower().strip()
    if dev == "cuda":
        try:
            import ctranslate2

            if ctranslate2.get_cuda_device_count() > 0:
                return "cuda", comp if comp in {"int8_float16", "float16", "int8"} else "int8_float16"
        except Exception:
            pass
        logger.warning("whisper_cuda_unavailable_fallback_cpu")
    return "cpu", "int8" if comp not in {"int8", "float32"} else comp


def _load_whisper(model_dir: Path, device: str, compute_type: str) -> Any:
    global _CACHED_MODEL, _CACHED_KEY

    key = (str(model_dir.resolve()), device, compute_type)
    with _MODEL_LOCK:
        if _CACHED_MODEL is not None and _CACHED_KEY == key:
            return _CACHED_MODEL

        if not all((model_dir / f).is_file() for f in _REQUIRED_FILES):
            raise FileNotFoundError(
                f"Whisper Small weights missing at {model_dir}. Run scripts/download_models.py."
            )

        from faster_whisper import WhisperModel

        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        threads = max(1, min(os.cpu_count() or 4, settings.TTS_THREADS or 4))
        model = WhisperModel(
            str(model_dir),
            device=device,
            compute_type=compute_type,
            cpu_threads=threads if device == "cpu" else 0,
            local_files_only=True,
        )
        _CACHED_MODEL = model
        _CACHED_KEY = key
        logger.info("whisper_stt_loaded", model_dir=str(model_dir), device=device, compute_type=compute_type)
        return model


def _decode_to_16k_mono_wav(audio_bytes: bytes, suffix: str = ".webm") -> tuple[np.ndarray, float]:
    """Convert any uploaded audio container to 16 kHz mono float32 PCM locally via FFmpeg."""
    if not audio_bytes or len(audio_bytes) < 64:
        raise ValueError("Audio recording is empty or too short.")

    temp_root = Path(settings.LOCAL_STORAGE_ROOT) / "processing" / "temporary_files"
    temp_root.mkdir(parents=True, exist_ok=True)
    safe_suffix = suffix if suffix.startswith(".") else f".{suffix}"

    with tempfile.NamedTemporaryFile(dir=temp_root, suffix=safe_suffix, delete=False) as src_f:
        src_path = Path(src_f.name)
        src_f.write(audio_bytes)
    dst_path = src_path.with_suffix(".16k.wav")

    try:
        ffmpeg = resolve_ffmpeg_exe()
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(src_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "wav",
                str(dst_path),
            ],
            capture_output=True,
            timeout=30,
        )
        if proc.returncode != 0 or not dst_path.is_file() or dst_path.stat().st_size < 44:
            raise ValueError("Could not decode audio recording. Please try recording again.")

        samples, sr = sf.read(str(dst_path), dtype="float32")
        if samples.ndim > 1:
            samples = samples.mean(axis=1)
        duration = float(len(samples)) / float(sr) if sr > 0 else 0.0
        return samples, duration
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Audio conversion timed out.") from exc
    finally:
        src_path.unlink(missing_ok=True)
        dst_path.unlink(missing_ok=True)


class WhisperLocalSTTProvider:
    """Local faster-whisper Small INT8 STT engine."""

    def __init__(
        self,
        model_dir: Path | None = None,
        device: str | None = None,
        compute_type: str | None = None,
    ) -> None:
        self._model_dir = model_dir or _resolve_model_dir()
        self._requested_device = device or settings.STT_DEVICE
        self._requested_compute = compute_type or settings.STT_COMPUTE_TYPE

    @property
    def model_dir(self) -> Path:
        return self._model_dir

    @property
    def is_available(self) -> bool:
        return all(
            (self._model_dir / rel).is_file() and (self._model_dir / rel).stat().st_size > 0
            for rel in _REQUIRED_FILES
        )

    def status_snapshot(self) -> dict[str, Any]:
        dev, comp = _resolve_device_and_compute(self._requested_device, self._requested_compute)
        missing = [
            rel
            for rel in _REQUIRED_FILES
            if not ((self._model_dir / rel).is_file() and (self._model_dir / rel).stat().st_size > 0)
        ]
        return {
            "provider": "local",
            "status": "READY" if self.is_available else "NOT_CONFIGURED",
            "model": settings.STT_MODEL,
            "device": dev,
            "compute_type": comp,
            "local_inference": True,
            "max_audio_seconds": settings.STT_MAX_AUDIO_SECONDS,
            "missing_files": missing,
        }

    def transcribe_sync(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "recording.webm",
        language_hint: str | None = None,
    ) -> STTResult:
        if not self.is_available:
            raise FileNotFoundError(
                f"Whisper Small weights missing at {self._model_dir}. Run scripts/download_models.py."
            )

        suffix = Path(filename).suffix.lower() or ".webm"
        samples, duration = _decode_to_16k_mono_wav(audio_bytes, suffix=suffix)

        if duration < 0.25:
            raise ValueError("Recording is too short (minimum 0.25 seconds).")
        if duration > settings.STT_MAX_AUDIO_SECONDS:
            raise ValueError(
                f"Recording exceeds maximum length ({settings.STT_MAX_AUDIO_SECONDS} seconds)."
            )

        dev, comp = _resolve_device_and_compute(self._requested_device, self._requested_compute)

        # Silence / near-zero energy check before running Whisper
        rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
        if rms < 0.002:
            return STTResult(
                text="",
                language=language_hint or "unknown",
                language_probability=0.0,
                duration_sec=round(duration, 3),
                latency_ms=0.0,
                model=settings.STT_MODEL,
                device=dev,
                compute_type=comp,
                is_silent=True,
                segments=[],
            )

        model = _load_whisper(self._model_dir, device=dev, compute_type=comp)
        lang_arg = None
        if language_hint and language_hint.lower() in {"en", "hi", "mr", "bn", "gu", "ta", "te", "kn", "ml", "pa", "or"}:
            lang_arg = language_hint.lower()

        # Concise domain prompts improve Devanagari & technical term accuracy without slowing decode
        initial_prompts = {
            "mr": "हा विज्ञान आणि गणिताचा प्रश्न आहे. न्यूटनचा नियम, बल, वस्तुमान, त्वरण.",
            "hi": "यह विज्ञान और गणित का प्रश्न है। न्यूटन का नियम, बल, द्रव्यमान, त्वरण.",
            "en": "Science and mathematics question: Newton's law, force, mass, acceleration, photosynthesis.",
        }
        prompt = initial_prompts.get(lang_arg) if lang_arg else None

        started = time.perf_counter()
        raw_segs, info = model.transcribe(
            samples,
            language=lang_arg,
            initial_prompt=prompt,
            beam_size=1,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
            compression_ratio_threshold=2.4,
            without_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 350},
        )
        segs_out: list[dict[str, Any]] = []
        texts: list[str] = []
        for s in raw_segs:
            t = (s.text or "").strip()
            if t:
                texts.append(t)
                segs_out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": t})
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)

        full_text = " ".join(texts).strip()
        logger.info(
            "whisper_stt_done",
            language=info.language,
            prob=round(float(info.language_probability or 0.0), 3),
            duration_sec=round(duration, 2),
            latency_ms=elapsed_ms,
            device=dev,
            compute_type=comp,
        )
        return STTResult(
            text=full_text,
            language=str(info.language or "unknown"),
            language_probability=round(float(info.language_probability or 0.0), 3),
            duration_sec=round(duration, 3),
            latency_ms=elapsed_ms,
            model=settings.STT_MODEL,
            device=dev,
            compute_type=comp,
            is_silent=not bool(full_text),
            segments=segs_out,
        )

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "recording.webm",
        language_hint: str | None = None,
    ) -> STTResult:
        return await asyncio.to_thread(
            self.transcribe_sync,
            audio_bytes,
            filename=filename,
            language_hint=language_hint,
        )
