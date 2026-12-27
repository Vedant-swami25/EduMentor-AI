"""Synchronized WebVTT caption generator across video segment boundaries."""
from __future__ import annotations

import textwrap
from dataclasses import dataclass


@dataclass(frozen=True)
class CaptionCue:
    start_sec: float
    end_sec: float
    text: str


def _fmt_vtt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}.{ms:03d}"


def build_caption_cues(
    text: str, start_offset: float, duration_sec: float, max_chars: int = 84
) -> list[CaptionCue]:
    """Split a segment caption evenly into readable timed WebVTT cues."""
    clean = " ".join((text or "").split())
    if not clean or duration_sec <= 0:
        return []
    chunks = textwrap.wrap(clean, width=max_chars) or [clean]
    total_chars = max(1, sum(len(c) for c in chunks))
    cues: list[CaptionCue] = []
    cur = start_offset
    for i, chunk in enumerate(chunks):
        span = (
            (start_offset + duration_sec - cur)
            if i == len(chunks) - 1
            else duration_sec * (len(chunk) / total_chars)
        )
        cues.append(CaptionCue(start_sec=round(cur, 3), end_sec=round(cur + span, 3), text=chunk))
        cur += span
    return cues


def render_webvtt(cues: list[CaptionCue]) -> str:
    lines = ["WEBVTT", ""]
    for idx, cue in enumerate(cues, start=1):
        lines.append(str(idx))
        lines.append(f"{_fmt_vtt_time(cue.start_sec)} --> {_fmt_vtt_time(cue.end_sec)}")
        lines.append(cue.text)
        lines.append("")
    return "\n".join(lines)
