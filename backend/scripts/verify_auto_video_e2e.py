"""Focused live E2E test: broad topic check + REAL en/hi/hinglish MP4 renders via Mithi + FFmpeg."""
from __future__ import annotations

import asyncio
import shutil
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.avatar.lipsync import build_viseme_timeline  # noqa: E402
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider  # noqa: E402
from app.ai.video.auto_script_generator import (  # noqa: E402
    auto_script_to_teaching_script,
    generate_auto_video_script,
)
from app.ai.video.video_composer import RenderSegmentInput, compose_video_part  # noqa: E402
from app.core.config import settings  # noqa: E402


async def main() -> None:
    # 1. Broad-topic handling check (live Nemotron)
    t0 = time.perf_counter()
    broad = await generate_auto_video_script(
        topic="Physics",
        class_level=10,
        board="CBSE",
        language="en",
    )
    print(
        f"BROAD_CHECK: wall_s={time.perf_counter()-t0:.2f}s is_broad={broad.is_broad_topic} "
        f"complexity={broad.complexity} suggested={broad.suggested_subtopics}"
    )

    # 2. Full real MP4 generation (en, hi, hinglish — first 2 segments each)
    tts = MithiLocalTTSProvider()
    out_root = Path(r"D:\EduMentorAI\processing\temporary_files\e2e_final")
    cases = [
        ("Photosynthesis", 10, "CBSE", "Science", "en", "charvi"),
        ("Revolt of 1857", 8, "ICSE", "History", "hi", "charvi"),
        ("Newton's Second Law", 9, "CBSE", "Physics", "hinglish", "satvik"),
    ]
    try:
        for topic, cls_lvl, board, subj, lang, voice in cases:
            t_all = time.perf_counter()
            sc = await generate_auto_video_script(
                topic=topic,
                class_level=cls_lvl,
                board=board,
                subject=subj,
                language=lang,
            )
            t_script = time.perf_counter() - t_all
            ts = auto_script_to_teaching_script(sc, language=lang)

            render_segs = []
            tts_s = 0.0
            for seg in ts.segments[:2]:
                t_tts = time.perf_counter()
                synth = await tts.synthesize(
                    text=seg.narration_text[:280],
                    voice_id=voice,
                    language=lang,
                )
                tts_s += time.perf_counter() - t_tts
                viseme_tl, _method = build_viseme_timeline(
                    text=seg.narration_text[:280],
                    wav_bytes=synth.wav_bytes,
                )
                render_segs.append(
                    RenderSegmentInput(
                        title=seg.title,
                        caption_text=seg.caption_text,
                        visual_type=seg.visual_type,
                        visual_payload=seg.visual_payload,
                        layout_type=seg.layout_type,
                        avatar_expression=seg.avatar_expression,
                        avatar_gesture=seg.avatar_gesture,
                        wav_bytes=synth.wav_bytes,
                        duration_sec=synth.duration_sec,
                        viseme_timeline=viseme_tl,
                        subject_tag=subj,
                    )
                )

            t_comp = time.perf_counter()
            mp4 = compose_video_part(
                render_segs,
                avatar_id="ananya_2d",
                width=settings.VIDEO_WIDTH,
                height=settings.VIDEO_HEIGHT,
                fps=settings.VIDEO_FPS,
                temp_dir=out_root / lang,
            )
            comp_s = time.perf_counter() - t_comp
            valid_mp4 = b"ftyp" in mp4.mp4_bytes[:32]
            print(
                f"E2E_MP4_OK [{lang}] '{topic}': valid_mp4={valid_mp4} "
                f"dur={mp4.duration_sec:.1f}s size={len(mp4.mp4_bytes)/1024:.1f}KB "
                f"res={mp4.width}x{mp4.height}@{mp4.fps}fps "
                f"script_s={t_script:.2f}s tts_s={tts_s:.2f}s compose_s={comp_s:.2f}s "
                f"vtt_cues={mp4.vtt_content.count('-->')}"
            )
    finally:
        if out_root.exists():
            shutil.rmtree(out_root, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
