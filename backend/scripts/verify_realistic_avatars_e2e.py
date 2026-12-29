"""Live Docker end-to-end verification: realistic human male & female teachers + Mithi TTS + MP4."""
from __future__ import annotations

import json
import subprocess
import time
import tracemalloc
from pathlib import Path

from app.ai.avatar.lipsync import build_viseme_timeline
from app.ai.avatar.photoreal_renderer import photoreal_avatar_status
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider
from app.ai.video.ffmpeg_utils import resolve_ffmpeg_exe
from app.ai.video.video_composer import RenderSegmentInput, compose_video_part

OUT_DIR = Path("/app/storage/processing/temporary_files/realistic_avatar_e2e")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_case(avatar_id: str, voice_id: str, label: str, title: str, text: str, visual_type: str, payload: dict) -> dict:
    status = photoreal_avatar_status(avatar_id)
    assert status["ready"] and status["has_exact_landmarks"], f"Avatar not ready: {status}"

    provider = MithiLocalTTSProvider()
    t0 = time.monotonic()
    tracemalloc.start()

    tts_res = provider.synthesize_sync(text=text, voice_id=voice_id, language="en")
    tts_sec = time.monotonic() - t0

    timeline, method = build_viseme_timeline(tts_res.wav_bytes, text)
    seg = RenderSegmentInput(
        title=title,
        caption_text=text,
        visual_type=visual_type,
        visual_payload=payload,
        layout_type="teacher_and_diagram",
        avatar_expression="explaining",
        avatar_gesture="explaining",
        wav_bytes=tts_res.wav_bytes,
        duration_sec=tts_res.duration_sec,
        viseme_timeline=timeline,
        subject_tag="Edumentor AI",
    )

    t1 = time.monotonic()
    composed = compose_video_part(
        [seg],
        avatar_id=avatar_id,
        width=1280,
        height=720,
        fps=15,
        temp_dir=OUT_DIR / label,
    )
    render_sec = time.monotonic() - t1
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    mp4_path = OUT_DIR / f"{label}.mp4"
    mp4_path.write_bytes(composed.mp4_bytes)
    (OUT_DIR / f"{label}.vtt").write_text(composed.vtt_content, encoding="utf-8")

    # Verify video & audio stream metadata and sync using ffprobe
    ffmpeg_exe = resolve_ffmpeg_exe()
    ffprobe = str(Path(ffmpeg_exe).with_name("ffprobe")) if Path(ffmpeg_exe).with_name("ffprobe").exists() else "ffprobe"
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    meta = json.loads(probe.stdout)
    streams = {s["codec_type"]: s for s in meta.get("streams", [])}
    v_dur = float(streams["video"].get("duration", 0))
    a_dur = float(streams["audio"].get("duration", 0))
    sync_diff_ms = round(abs(v_dur - a_dur) * 1000, 1)

    # Extract 3 key frames: talking open vowel (~0.9s), blink (~2.19s), later explaining (~4.2s)
    for tag, ts in (("talking", 0.9), ("blink", 2.19), ("diagram", min(max(0.5, v_dur - 1.0), 4.2))):
        out_png = OUT_DIR / f"{label}_{tag}.png"
        subprocess.run(
            [ffmpeg_exe, "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(out_png)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )

    return {
        "label": label,
        "avatar_id": avatar_id,
        "resolved_folder": status["resolved_folder"],
        "has_exact_landmarks": status["has_exact_landmarks"],
        "lipsync_method": method,
        "viseme_events": len(timeline),
        "tts_sec": round(tts_sec, 2),
        "render_sec": round(render_sec, 2),
        "total_sec": round(tts_sec + render_sec, 2),
        "peak_py_mem_mb": round(peak_bytes / (1024 * 1024), 1),
        "audio_dur_sec": round(a_dur, 3),
        "video_dur_sec": round(v_dur, 3),
        "av_sync_diff_ms": sync_diff_ms,
        "resolution": f"{streams['video'].get('width')}x{streams['video'].get('height')}",
        "fps": streams["video"].get("r_frame_rate"),
        "mp4_kb": round(len(composed.mp4_bytes) / 1024, 1),
        "vtt_bytes": len(composed.vtt_content),
    }


def main() -> None:
    results = [
        run_case(
            avatar_id="male_teacher_01",
            voice_id="satvik",
            label="male_prob_e2e",
            title="Understanding Probability",
            text="Hello students! Today we will learn probability. When you toss a fair coin, there is an equal chance of getting heads or tails.",
            visual_type="probability_visual",
            payload={"scene": "scale", "subtitle": "Chance of an event happening"},
        ),
        run_case(
            avatar_id="female_teacher_01",
            voice_id="charvi",
            label="female_photo_e2e",
            title="How Photosynthesis Works",
            text="Welcome everyone! Photosynthesis is how green plants make food using sunlight, water, and carbon dioxide inside their leaves.",
            visual_type="photosynthesis_diagram",
            payload={"subtitle": "Sunlight + Water + CO2 -> Food + O2"},
        ),
    ]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
