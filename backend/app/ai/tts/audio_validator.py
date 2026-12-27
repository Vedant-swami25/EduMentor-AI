"""Audio validation helper verifying WAV readability, duration plausibility & non-truncation."""
from __future__ import annotations

import io
import wave
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AudioValidationResult:
    valid: bool
    duration_sec: float
    sample_rate: int
    channels: int
    file_size: int
    error: str | None = None


def validate_wav_bytes(data: bytes, narration_text: str = "") -> AudioValidationResult:
    """Validate WAV header, non-empty frames, and plausible duration vs word count."""
    size = len(data)
    if size < 44:
        return AudioValidationResult(False, 0.0, 0, 0, size, "Audio payload is empty or too small.")

    try:
        with wave.open(io.BytesIO(data), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            channels = wf.getnchannels()
            if rate <= 0 or channels <= 0 or frames <= 0:
                return AudioValidationResult(
                    False, 0.0, rate, channels, size, "Audio contains zero readable frames."
                )
            duration = frames / float(rate)
    except wave.Error as exc:
        return AudioValidationResult(False, 0.0, 0, 0, size, f"Invalid WAV container: {exc}")

    if duration < 0.1:
        return AudioValidationResult(
            False, duration, rate, channels, size, f"Audio duration implausibly short ({duration:.2f}s)."
        )

    # Check obvious truncation for longer scripts (> 20 words expecting >= 2.0s)
    words = len((narration_text or "").split())
    if words >= 20 and duration < max(2.0, words * 0.12):
        return AudioValidationResult(
            False,
            duration,
            rate,
            channels,
            size,
            f"Audio appears truncated ({duration:.2f}s for {words} words).",
        )

    return AudioValidationResult(True, round(duration, 3), rate, channels, size)


def validate_wav_file(path: Path, narration_text: str = "") -> AudioValidationResult:
    if not path.exists() or not path.is_file():
        return AudioValidationResult(False, 0.0, 0, 0, 0, "Audio file does not exist.")
    return validate_wav_bytes(path.read_bytes(), narration_text=narration_text)


def wrap_pcm_to_wav(
    pcm_bytes: bytes,
    sample_rate: int = 24000,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    """Wrap raw linear PCM bytes (e.g., Gemini ``audio/L16``) into a standard RIFF WAV."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()
