"""FFmpeg discovery (honoring FFMPEG_PATH with automatic imageio_ffmpeg fallback)
and lossless WAV helpers.
"""
from __future__ import annotations

import io
import shutil
import wave
from pathlib import Path

from app.core.config import settings


def resolve_ffmpeg_exe() -> str:
    """Return usable FFmpeg executable path or raise RuntimeError if unavailable."""
    configured = (settings.FFMPEG_PATH or "").strip()
    if configured:
        cfg_path = Path(configured)
        if cfg_path.is_file():
            return str(cfg_path)
        found = shutil.which(configured)
        if found:
            return found

    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass

    raise RuntimeError(
        "FFmpeg executable not found. Configure FFMPEG_PATH or install imageio-ffmpeg."
    )


def generate_silence_wav(duration_sec: float = 1.0, sample_rate: int = 24000) -> bytes:
    """Generate clean PCM silence WAV bytes (used for pauses & deterministic tests)."""
    n_frames = max(1, int(sample_rate * duration_sec))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)
    return buf.getvalue()


def concat_wav_bytes(wav_list: list[bytes], pause_ms: int = 180) -> bytes:
    """Concatenate compatible PCM WAV payloads with a brief natural pause."""
    if not wav_list:
        return generate_silence_wav(0.2)
    if len(wav_list) == 1:
        return wav_list[0]

    frames_out: list[bytes] = []
    params = None
    for idx, blob in enumerate(wav_list):
        with wave.open(io.BytesIO(blob), "rb") as wf:
            cur_params = (wf.getnchannels(), wf.getsampwidth(), wf.getframerate())
            if params is None:
                params = cur_params
            frames_out.append(wf.readframes(wf.getnframes()))
            if idx < len(wav_list) - 1 and pause_ms > 0:
                pause_frames = int(params[2] * pause_ms / 1000.0)
                frames_out.append(b"\x00" * (pause_frames * params[0] * params[1]))

    assert params is not None
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setnchannels(params[0])
        out.setsampwidth(params[1])
        out.setframerate(params[2])
        for chunk in frames_out:
            out.writeframes(chunk)
    return buf.getvalue()
