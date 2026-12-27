"""Honest viseme lip-sync timeline builder.

Two explicit modes:
1. ``grapheme_vad_viseme`` — maps English, Hindi (Devanagari), and Hinglish text
   graphemes into 8 viseme mouth shapes (``SIL``, ``A``, ``E``, ``I``, ``O``,
   ``U``, ``FV``, ``MBP``), gated by real WAV RMS energy envelope so pauses and
   silence keep the mouth closed.
2. ``amplitude_fallback`` — used ONLY when narration text is absent; explicitly
   labeled so accurate phoneme sync is never falsely claimed.
"""
from __future__ import annotations

import io
import wave
from typing import Any

import numpy as np

# 8-shape viseme mapping for English/Hinglish letters
_LATIN_VISEME: dict[str, str] = {
    "a": "A",
    "e": "E",
    "i": "I",
    "o": "O",
    "u": "U",
    "y": "I",
    "m": "MBP",
    "b": "MBP",
    "p": "MBP",
    "f": "FV",
    "v": "FV",
    "w": "O",
}

# Devanagari vowel & labial/labiodental mappings for Hindi narration
_DEVANAGARI_VISEME: dict[str, str] = {
    "अ": "A",
    "आ": "A",
    "ा": "A",
    "इ": "I",
    "ई": "I",
    "ि": "I",
    "ी": "I",
    "उ": "U",
    "ऊ": "U",
    "ु": "U",
    "ू": "U",
    "ए": "E",
    "ऐ": "E",
    "े": "E",
    "ै": "E",
    "ओ": "O",
    "औ": "O",
    "ो": "O",
    "ौ": "O",
    "प": "MBP",
    "फ": "FV",
    "ब": "MBP",
    "भ": "MBP",
    "म": "MBP",
    "व": "FV",
}

_PAUSE_CHARS = frozenset({",", ";", ":", ".", "!", "?", "।", "\n"})


def _text_to_viseme_sequence(text: str) -> list[str]:
    seq: list[str] = []
    for ch in (text or "").lower():
        if ch in _PAUSE_CHARS:
            seq.append("SIL")
            seq.append("SIL")
        elif ch == " ":
            seq.append("SIL")
        elif ch in _LATIN_VISEME:
            seq.append(_LATIN_VISEME[ch])
        elif ch in _DEVANAGARI_VISEME:
            seq.append(_DEVANAGARI_VISEME[ch])
        elif ch.isalpha() or ("\u0900" <= ch <= "\u097f"):
            seq.append("E")
    return seq or ["SIL"]


def _compute_rms_envelope(
    wav_bytes: bytes, frame_ms: int = 50
) -> tuple[np.ndarray, float]:
    """Compute per-frame normalized RMS energy and total duration from WAV bytes."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        rate = wf.getframerate()
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())

    if not raw or rate <= 0:
        return np.zeros(1, dtype=np.float32), 0.0

    if sampwidth == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)

    duration = len(samples) / float(rate)
    step = max(1, int(rate * frame_ms / 1000.0))
    n_frames = max(1, (len(samples) + step - 1) // step)
    rms_vals = np.zeros(n_frames, dtype=np.float32)
    for i in range(n_frames):
        chunk = samples[i * step : (i + 1) * step]
        if len(chunk) > 0:
            rms_vals[i] = float(np.sqrt(np.mean(chunk * chunk)))

    peak = float(rms_vals.max()) if n_frames > 0 else 0.0
    if peak > 1e-5:
        rms_vals /= peak
    return rms_vals, duration


def build_viseme_timeline(
    wav_bytes: bytes,
    text: str = "",
    frame_ms: int = 50,
) -> tuple[list[dict[str, Any]], str]:
    """Return ``(viseme_events, lipsync_method)`` where each event has ``t_start``, ``t_end``, ``viseme``, ``energy``."""
    rms, duration = _compute_rms_envelope(wav_bytes, frame_ms=frame_ms)
    if duration <= 0.0:
        return [{"t_start": 0.0, "t_end": 0.05, "viseme": "SIL", "energy": 0.0}], "amplitude_fallback"

    silence_thresh = 0.08
    has_text = bool((text or "").strip())
    method = "grapheme_vad_viseme" if has_text else "amplitude_fallback"
    visemes = _text_to_viseme_sequence(text) if has_text else []

    active_indices = [i for i, v in enumerate(rms) if float(v) >= silence_thresh]
    n_active = max(1, len(active_indices))
    active_cursor = 0

    raw_events: list[dict[str, Any]] = []
    step_sec = frame_ms / 1000.0

    for i, energy in enumerate(rms):
        e = float(energy)
        t_start = round(i * step_sec, 3)
        t_end = round(min(duration, (i + 1) * step_sec), 3)
        if e < silence_thresh:
            viseme = "SIL"
        elif has_text:
            pos = min(len(visemes) - 1, int(active_cursor * len(visemes) / n_active))
            viseme = visemes[pos]
            active_cursor += 1
        else:
            # Explicit amplitude-only fallback
            viseme = "O" if e > 0.6 else "A" if e > 0.3 else "E"

        raw_events.append(
            {"t_start": t_start, "t_end": t_end, "viseme": viseme, "energy": round(e, 3)}
        )

    # Coalesce adjacent identical visemes to keep DB JSON compact
    merged: list[dict[str, Any]] = []
    for ev in raw_events:
        if merged and merged[-1]["viseme"] == ev["viseme"]:
            merged[-1]["t_end"] = ev["t_end"]
            merged[-1]["energy"] = max(merged[-1]["energy"], ev["energy"])
        else:
            merged.append(ev)

    return merged, method


def viseme_at_time(timeline: list[dict[str, Any]], t_sec: float) -> tuple[str, float]:
    """Lookup active viseme and energy at timestamp ``t_sec``."""
    if not timeline:
        return "SIL", 0.0
    for ev in timeline:
        if ev["t_start"] <= t_sec <= ev["t_end"]:
            return str(ev["viseme"]), float(ev.get("energy", 0.0))
    return "SIL", 0.0
