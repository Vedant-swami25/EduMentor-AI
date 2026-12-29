"""FFmpeg 16:9 Golden & Black digital classroom video composer.

Guarantees:
- NO permanently burned-in captions! Synchronized WebVTT subtitle tracks are
  returned separately so students toggle Closed Captions (CC) ON/OFF at any time.
- Full-upper-body animated 2D teacher avatar with arms, hands, gestures & lip-sync.
- Progressive animated educational visuals (quantized animation steps for CPU efficiency).
- Multi-layout switching per segment (`teacher_and_diagram`, `full_visual`,
  `formula_focused`, `teacher_focused`, `summary_layout`).
- H.264 (yuv420p) + AAC 44.1 kHz MP4 streamed via rawvideo stdin (low RAM footprint).
"""
from __future__ import annotations

import io
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from app.ai.avatar.avatar_registry import get_avatar_preset
from app.ai.avatar.avatar_renderer import avatar_state_key, render_avatar_frame
from app.ai.avatar.lipsync import viseme_at_time
from app.ai.video.caption_builder import CaptionCue, build_caption_cues, render_webvtt
from app.ai.video.ffmpeg_utils import concat_wav_bytes, resolve_ffmpeg_exe
from app.ai.visuals.visual_generator import BG_DARK, GOLD, render_visual_panel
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
    subject_tag: str = "Edumentor AI"
    language: str = "en"


@dataclass
class ComposedVideoOutput:
    mp4_bytes: bytes
    vtt_content: str
    thumbnail_png: bytes
    duration_sec: float
    width: int
    height: int
    fps: int


def _layout_geometry(layout_type: str, width: int, height: int) -> tuple[int, int, int, int, int, int, int, int]:
    """Return (av_x, av_y, av_w, av_h, vis_x, vis_y, vis_w, vis_h) using full clean frame (no burned captions)."""
    pad = 14
    usable_h = height - pad * 2
    if layout_type == "teacher_focused":
        av_w = int(width * 0.40)
        vis_w = width - av_w - pad * 3
        return pad, pad, av_w, usable_h, av_w + pad * 2, pad, vis_w, usable_h
    if layout_type == "full_visual":
        pip_w, pip_h = 220, 240
        pip_x, pip_y = width - pip_w - pad - 8, height - pip_h - pad - 8
        return pip_x, pip_y, pip_w, pip_h, pad, pad, width - pad * 2, usable_h
    if layout_type == "formula_focused":
        vis_w = int(width * 0.66)
        av_w = width - vis_w - pad * 3
        return vis_w + pad * 2, pad, av_w, usable_h, pad, pad, vis_w, usable_h
    # teacher_and_diagram | summary_layout
    av_w = int(width * 0.34)
    vis_w = width - av_w - pad * 3
    return pad, pad, av_w, usable_h, av_w + pad * 2, pad, vis_w, usable_h


def _compose_frame(
    layout_type: str,
    base_canvas: Image.Image,
    avatar_img: Image.Image,
    av_pos: tuple[int, int],
) -> Image.Image:
    """Paste dynamic teacher sprite cleanly onto pre-rendered classroom visual base."""
    canvas = base_canvas.copy()
    if layout_type == "full_visual":
        pip_x, pip_y = av_pos
        pip_w, pip_h = avatar_img.size
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle(
            [pip_x - 3, pip_y - 3, pip_x + pip_w + 3, pip_y + pip_h + 3],
            radius=16,
            fill=GOLD,
        )
    canvas.paste(avatar_img, av_pos)
    return canvas


@lru_cache(maxsize=2)
def detect_video_encoder_args(ffmpeg_exe: str) -> tuple[str, ...]:
    """Probe NVIDIA NVENC once; fall back transparently to fast CPU libx264."""
    try:
        probe = subprocess.run(
            [
                ffmpeg_exe,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=256x144:r=15:d=0.2",
                "-c:v",
                "h264_nvenc",
                "-preset",
                "p3",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            timeout=10,
        )
        if probe.returncode == 0:
            return ("-c:v", "h264_nvenc", "-preset", "p3", "-cq", "28")
    except Exception:
        pass
    return ("-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "26")


def compose_video_part(
    segments: list[RenderSegmentInput],
    *,
    avatar_id: str | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int | None = None,
    temp_dir: Path,
) -> ComposedVideoOutput:
    """Compose one clean 16:9 MP4 video part (separate WebVTT track, zero burned-in captions)."""
    if not segments:
        raise ValueError("Cannot compose video from zero segments.")

    w = width or settings.VIDEO_WIDTH
    h = height or settings.VIDEO_HEIGHT
    target_fps = fps or settings.VIDEO_FPS
    ffmpeg_exe = resolve_ffmpeg_exe()
    preset = get_avatar_preset(avatar_id)
    temp_dir.mkdir(parents=True, exist_ok=True)

    pause_ms = 180
    combined_wav = concat_wav_bytes([s.wav_bytes for s in segments], pause_ms=pause_ms)
    wav_path = temp_dir / "combined_audio.wav"
    mp4_path = temp_dir / "output_part.mp4"
    wav_path.write_bytes(combined_wav)

    all_cues: list[CaptionCue] = []
    seg_offsets: list[tuple[RenderSegmentInput, float, float]] = []
    offset = 0.0
    for idx, seg in enumerate(segments):
        all_cues.extend(build_caption_cues(seg.caption_text, offset, seg.duration_sec))
        seg_offsets.append((seg, offset, seg.duration_sec))
        offset += seg.duration_sec + (pause_ms / 1000.0 if idx < len(segments) - 1 else 0.0)
    total_duration = round(offset, 3)

    encoder_args = detect_video_encoder_args(ffmpeg_exe)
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
        *encoder_args,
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
    avatar_cache: dict[tuple, Image.Image] = {}
    anim_steps = 8  # Smooth progressive visual updates with minimal CPU overhead

    try:
        assert proc.stdin is not None
        for seg_idx, (seg, start_t, dur) in enumerate(seg_offsets):
            av_x, av_y, av_w, av_h, vis_x, vis_y, vis_w, vis_h = _layout_geometry(
                seg.layout_type, w, h
            )
            visual_base_cache: dict[int, Image.Image] = {}
            last_frame_key: tuple | None = None
            last_frame_bytes: bytes = b""
            n_frames = max(1, int(round(dur * target_fps)))

            for f_idx in range(n_frames):
                local_t = f_idx / float(target_fps)
                global_t = start_t + local_t
                viseme, energy = viseme_at_time(seg.viseme_timeline, local_t)

                # Smooth discrete visual animation step (0..anim_steps)
                step_bucket = min(anim_steps, int((local_t / max(0.01, dur)) * (anim_steps + 1)))
                av_key = avatar_state_key(
                    width=av_w,
                    height=av_h,
                    t_sec=global_t,
                    viseme=viseme,
                    expression=seg.avatar_expression,
                    gesture=seg.avatar_gesture,
                    energy=energy,
                    avatar_id=preset.id,
                )
                frame_key = (seg_idx, step_bucket, av_key)

                if frame_key == last_frame_key and last_frame_bytes:
                    proc.stdin.write(last_frame_bytes)
                    continue

                base_canvas = visual_base_cache.get(step_bucket)
                if base_canvas is None:
                    prog = step_bucket / float(anim_steps)
                    vis_img = render_visual_panel(
                        width=vis_w,
                        height=vis_h,
                        visual_type=seg.visual_type,
                        title=seg.title,
                        payload=seg.visual_payload,
                        subject_tag=seg.subject_tag,
                        anim_progress=prog,
                        language=seg.language,
                    )
                    base_canvas = Image.new("RGB", (w, h), BG_DARK)
                    base_canvas.paste(vis_img, (vis_x, vis_y))
                    visual_base_cache[step_bucket] = base_canvas

                av_img = avatar_cache.get(av_key)
                if av_img is None:
                    av_img = render_avatar_frame(
                        width=av_w,
                        height=av_h,
                        t_sec=global_t,
                        viseme=viseme,
                        expression=seg.avatar_expression,
                        gesture=seg.avatar_gesture,
                        energy=energy,
                        preset=preset,
                        point_dir=-1 if seg.layout_type in {"formula_focused", "full_visual"} else 1,
                    )
                    if len(avatar_cache) < 512:
                        avatar_cache[av_key] = av_img

                frame = _compose_frame(seg.layout_type, base_canvas, av_img, (av_x, av_y))
                if not thumbnail_png and step_bucket >= 2:
                    tbuf = io.BytesIO()
                    frame.save(tbuf, format="PNG")
                    thumbnail_png = tbuf.getvalue()

                last_frame_bytes = frame.tobytes()
                last_frame_key = frame_key
                proc.stdin.write(last_frame_bytes)

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait(timeout=180)
        if ret != 0:
            raise RuntimeError(f"FFmpeg exited with code {ret}: {stderr_out[-400:]}")
    except Exception:
        proc.kill()
        proc.wait()
        raise

    if not thumbnail_png:
        fallback = Image.new("RGB", (w, h), BG_DARK)
        tbuf = io.BytesIO()
        fallback.save(tbuf, format="PNG")
        thumbnail_png = tbuf.getvalue()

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
