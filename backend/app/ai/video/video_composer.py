"""FFmpeg 16:9 teaching video composer combining:
- Animated lightweight 2D AI teacher avatar (viseme lip-sync, blinks, gestures)
- Subject-aware non-overlapping educational visuals
- Readable synchronized bottom captions (English, Hindi Devanagari, Hinglish)
- Multi-layout switching per segment
- H.264 (yuv420p) + AAC 44.1 kHz MP4 streamed via rawvideo stdin (zero frame clutter)
"""
from __future__ import annotations

import io
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from app.ai.avatar.avatar_registry import get_avatar_preset
from app.ai.avatar.avatar_renderer import render_avatar_frame
from app.ai.avatar.lipsync import viseme_at_time
from app.ai.video.caption_builder import CaptionCue, build_caption_cues, render_webvtt
from app.ai.video.ffmpeg_utils import concat_wav_bytes, resolve_ffmpeg_exe
from app.ai.visuals.visual_generator import load_font, render_visual_panel
from app.core.config import settings


@dataclass
class RenderSegmentInput:
    title: str
    caption_text: str
    visual_type: str
    visual_payload: dict[str, Any]
    layout_type: str
    avatar_expression: str
    avatar_gesture: str
    wav_bytes: bytes
    duration_sec: float
    viseme_timeline: list[dict[str, Any]]
    subject_tag: str = "EduMentorAI"


@dataclass
class ComposedVideoOutput:
    mp4_bytes: bytes
    vtt_content: str
    thumbnail_png: bytes
    duration_sec: float
    width: int
    height: int
    fps: int


def _active_caption_text(cues: list[CaptionCue], t_sec: float) -> str:
    for cue in cues:
        if cue.start_sec <= t_sec <= cue.end_sec:
            return cue.text
    return ""


def _draw_caption_bar(
    canvas: Image.Image, text: str, width: int, height: int
) -> None:
    if not text:
        return
    draw = ImageDraw.Draw(canvas)
    bar_h = 68
    y0 = height - bar_h - 14
    draw.rounded_rectangle(
        [48, y0, width - 48, height - 14],
        radius=14,
        fill=(15, 23, 42),
    )
    font = load_font(22, bold=False, text=text)
    draw.text((76, y0 + 20), text[:92], font=font, fill="#F8FAFC")


def _compose_frame(
    seg: RenderSegmentInput,
    visual_img: Image.Image,
    avatar_img: Image.Image,
    caption: str,
    width: int,
    height: int,
) -> Image.Image:
    canvas = Image.new("RGB", (width, height), "#F1F5F9")
    usable_h = height - 92  # reserve bottom caption strip cleanly

    if seg.layout_type == "teacher_focused":
        # Centered large avatar + side note card
        av_w = int(width * 0.44)
        vis_w = width - av_w - 36
        canvas.paste(avatar_img.resize((av_w, usable_h)), (16, 12))
        canvas.paste(visual_img.resize((vis_w, usable_h)), (av_w + 24, 12))
    elif seg.layout_type == "full_visual":
        # Full-width diagram with compact corner avatar indicator (never covers diagram center)
        canvas.paste(visual_img.resize((width - 24, usable_h)), (12, 12))
        pip_w, pip_h = 190, 150
        pip_x, pip_y = width - pip_w - 26, usable_h - pip_h + 4
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle([pip_x - 4, pip_y - 4, pip_x + pip_w + 4, pip_y + pip_h + 4], radius=14, fill="#FFFFFF")
        canvas.paste(avatar_img.resize((pip_w, pip_h)), (pip_x, pip_y))
    elif seg.layout_type == "formula_focused":
        vis_w = int(width * 0.70)
        av_w = width - vis_w - 32
        canvas.paste(visual_img.resize((vis_w, usable_h)), (12, 12))
        canvas.paste(avatar_img.resize((av_w, usable_h)), (vis_w + 20, 12))
    else:  # teacher_and_diagram | summary_layout
        av_w = int(width * 0.31)
        vis_w = width - av_w - 32
        canvas.paste(avatar_img.resize((av_w, usable_h)), (12, 12))
        canvas.paste(visual_img.resize((vis_w, usable_h)), (av_w + 20, 12))

    _draw_caption_bar(canvas, caption, width, height)
    return canvas


def compose_video_part(
    segments: list[RenderSegmentInput],
    *,
    avatar_id: str | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int | None = None,
    temp_dir: Path,
) -> ComposedVideoOutput:
    """Compose one MP4 video part (<= 600s) using FFmpeg rawvideo piping."""
    if not segments:
        raise ValueError("Cannot compose video from zero segments.")

    w = width or settings.VIDEO_WIDTH
    h = height or settings.VIDEO_HEIGHT
    target_fps = fps or settings.VIDEO_FPS
    ffmpeg_exe = resolve_ffmpeg_exe()
    preset = get_avatar_preset(avatar_id)
    temp_dir.mkdir(parents=True, exist_ok=True)

    # Concatenate WAV audio & build synchronized WebVTT cues
    pause_ms = 180
    combined_wav = concat_wav_bytes([s.wav_bytes for s in segments], pause_ms=pause_ms)
    wav_path = temp_dir / "combined_audio.wav"
    mp4_path = temp_dir / "output_part.mp4"
    wav_path.write_bytes(combined_wav)

    all_cues: list[CaptionCue] = []
    seg_offsets: list[tuple[RenderSegmentInput, float, float, list[CaptionCue]]] = []
    offset = 0.0
    for idx, seg in enumerate(segments):
        cues = build_caption_cues(seg.caption_text, offset, seg.duration_sec)
        all_cues.extend(cues)
        seg_offsets.append((seg, offset, seg.duration_sec, cues))
        offset += seg.duration_sec + (pause_ms / 1000.0 if idx < len(segments) - 1 else 0.0)
    total_duration = round(offset, 3)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(target_fps),
        "-i",
        "-",
        "-i",
        str(wav_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-b:a",
        "128k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(mp4_path),
    ]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    thumbnail_png = b""
    try:
        assert proc.stdin is not None
        for seg, start_t, dur, cues in seg_offsets:
            usable_h = h - 92
            # Pre-render static visual panel ONCE per segment for fast CPU rendering
            vis_img = render_visual_panel(
                width=int(w * 0.68) if seg.layout_type != "full_visual" else w - 24,
                height=usable_h,
                visual_type=seg.visual_type,
                title=seg.title,
                payload=seg.visual_payload,
                subject_tag=seg.subject_tag,
            )
            av_w = int(w * 0.34)
            n_frames = max(1, int(round(dur * target_fps)))
            for f_idx in range(n_frames):
                local_t = f_idx / float(target_fps)
                global_t = start_t + local_t
                viseme, energy = viseme_at_time(seg.viseme_timeline, local_t)
                av_img = render_avatar_frame(
                    width=av_w,
                    height=usable_h,
                    t_sec=global_t,
                    viseme=viseme,
                    expression=seg.avatar_expression,
                    gesture=seg.avatar_gesture,
                    energy=energy,
                    preset=preset,
                )
                cap_text = _active_caption_text(cues, global_t)
                frame = _compose_frame(seg, vis_img, av_img, cap_text, w, h)
                if not thumbnail_png:
                    tbuf = io.BytesIO()
                    frame.save(tbuf, format="PNG")
                    thumbnail_png = tbuf.getvalue()
                proc.stdin.write(frame.tobytes())

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait(timeout=180)
        if ret != 0:
            raise RuntimeError(f"FFmpeg exited with code {ret}: {stderr_out[-400:]}")
    except Exception:
        proc.kill()
        proc.wait()
        raise

    mp4_bytes = mp4_path.read_bytes()
    return ComposedVideoOutput(
        mp4_bytes=mp4_bytes,
        vtt_content=render_webvtt(all_cues),
        thumbnail_png=thumbnail_png,
        duration_sec=total_duration,
        width=w,
        height=h,
        fps=target_fps,
    )
