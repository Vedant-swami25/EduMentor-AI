"""Phase 3 unit tests: Local Mithi v1 Edge TTS, Local Whisper Small STT,
voice registry, segmentation, WAV validation, lip-sync visemes, 2D avatar rendering,
subject-aware diagrams, 10-minute partitioning, WebVTT captions, and REAL FFmpeg MP4.
"""
from __future__ import annotations

import io
import math
import struct
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app.ai.avatar.avatar_renderer import render_avatar_frame
from app.ai.avatar.lipsync import build_viseme_timeline, viseme_at_time
from app.ai.stt.whisper_stt_provider import WhisperLocalSTTProvider
from app.ai.tts.audio_cache import compute_tts_cache_key
from app.ai.tts.audio_validator import validate_wav_bytes, wrap_pcm_to_wav
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider, normalize_lang_for_mithi
from app.ai.tts.speech_segmenter import split_narration_for_tts
from app.ai.tts.voice_registry import get_voice, is_valid_voice, list_voices
from app.ai.video.caption_builder import build_caption_cues, render_webvtt
from app.ai.video.ffmpeg_utils import concat_wav_bytes, resolve_ffmpeg_exe
from app.ai.video.script_builder import build_script_from_lesson
from app.ai.video.video_composer import RenderSegmentInput, compose_video_part
from app.ai.visuals.visual_generator import render_visual_panel


def _make_tone_wav(duration_sec: float = 0.8, sample_rate: int = 24000) -> bytes:
    """Create a realistic modulated speech-like tone WAV with a short silent tail."""
    n = int(sample_rate * duration_sec)
    frames = bytearray()
    for i in range(n):
        t = i / sample_rate
        if t > duration_sec * 0.8:
            val = 0
        else:
            env = 0.6 + 0.4 * math.sin(2 * math.pi * 4.0 * t)
            val = int(12000 * env * math.sin(2 * math.pi * 220.0 * t))
        frames.extend(struct.pack("<h", val))
    return wrap_pcm_to_wav(bytes(frames), sample_rate=sample_rate)


def test_voice_registry_and_speech_segmenter_multilingual():
    voices = list_voices("hi")
    assert len(voices) == 10
    assert get_voice("charvi").voice_id == "charvi"
    assert get_voice("satvik").voice_id == "satvik"
    assert get_voice("unknown_voice").voice_id == "charvi"
    assert is_valid_voice("vaidehi") is True
    assert is_valid_voice("Kore") is False

    # Hindi Devanagari sentence splitting preserves danda boundaries
    hi_text = "प्रकाश संश्लेषण एक जैविक प्रक्रिया है। पौधे सूर्य के प्रकाश से भोजन बनाते हैं। क्लोरोफिल आवश्यक है।"
    chunks = split_narration_for_tts(hi_text, max_chars=55)
    assert len(chunks) >= 2
    assert all(len(c) <= 60 for c in chunks)


def test_wav_validation_and_concat():
    wav = _make_tone_wav(1.0)
    ok = validate_wav_bytes(wav, narration_text="Hello world")
    assert ok.valid is True
    assert 0.95 <= ok.duration_sec <= 1.05

    assert validate_wav_bytes(b"bad").valid is False
    assert validate_wav_bytes(wav, narration_text="word " * 40).valid is False

    joined = concat_wav_bytes([wav, wav], pause_ms=200)
    jres = validate_wav_bytes(joined)
    assert jres.valid is True
    assert jres.duration_sec >= 2.1


def test_tts_cache_key_deterministic():
    k1 = compute_tts_cache_key("Hello   World", "en", "charvi", "mithi-v1-edge")
    k2 = compute_tts_cache_key("hello world", "en", "charvi", "mithi-v1-edge")
    k3 = compute_tts_cache_key("hello world", "hi", "charvi", "mithi-v1-edge")
    assert k1 == k2
    assert k1 != k3


def test_local_mithi_and_whisper_status_and_validation(tmp_path: Path):
    assert normalize_lang_for_mithi("hinglish") == "hi"
    assert normalize_lang_for_mithi("mr") == "mr"
    assert normalize_lang_for_mithi("en") == "en"

    missing_dir = tmp_path / "no_model_here"
    tts = MithiLocalTTSProvider(model_dir=missing_dir)
    assert tts.is_available is False
    t_snap = tts.status_snapshot()
    assert t_snap["provider"] == "local"
    assert t_snap["status"] == "NOT_CONFIGURED"
    assert t_snap["local_inference"] is True
    with pytest.raises(ValueError, match="empty"):
        tts.synthesize_sync(text="   ")
    with pytest.raises(FileNotFoundError):
        tts.synthesize_sync(text="Hello")

    stt = WhisperLocalSTTProvider(model_dir=missing_dir)
    assert stt.is_available is False
    s_snap = stt.status_snapshot()
    assert s_snap["provider"] == "local"
    assert s_snap["status"] == "NOT_CONFIGURED"
    assert s_snap["compute_type"] == "int8"

    # Real local STT silence & invalid validation (when model exists)
    real_stt = WhisperLocalSTTProvider()
    if real_stt.is_available:
        buf = io.BytesIO()
        sf.write(buf, np.zeros(16000, dtype=np.float32), 16000, format="WAV", subtype="PCM_16")
        sil = real_stt.transcribe_sync(buf.getvalue(), filename="silence.wav")
        assert sil.is_silent is True
        assert sil.text == ""
        with pytest.raises(ValueError):
            real_stt.transcribe_sync(b"not-valid-audio-data" * 10, filename="bad.wav")


def test_script_builder_enforces_10_minute_max_parts():
    long_lesson = {
        "lesson_title": "Comprehensive Physics",
        "learning_objectives": ["Understand mechanics"],
        "prerequisite_knowledge": ["Basic algebra"],
        "introduction": "word " * 400,
        "main_concepts": [
            {"title": "Force Formula", "explanation": "F = m * a. " + ("detail " * 500)},
            {"title": "Energy", "explanation": "KE = 0.5 * m * v^2. " + ("detail " * 500)},
        ],
        "step_by_step_explanations": [{"step_number": 1, "heading": "Measure", "detail": "Find mass"}],
        "examples": ["Moving car"],
        "real_world_applications": ["Rockets"],
        "common_mistakes": ["Confusing mass and weight"],
        "summary": ["Force drives acceleration."],
        "suggested_next_topic": "Momentum",
    }
    script = build_script_from_lesson(long_lesson, language="en", max_part_seconds=600)
    assert script.total_parts >= 2
    assert any(s.visual_type == "formula_card" for s in script.segments)
    assert any(s.visual_type == "concept_diagram" for s in script.segments)


def test_lipsync_avatar_visuals_and_real_ffmpeg_mp4(tmp_path: Path):
    ffmpeg_exe = resolve_ffmpeg_exe()
    assert Path(ffmpeg_exe).exists()

    wav = _make_tone_wav(0.8)
    timeline, method = build_viseme_timeline(wav, text="Hello students, प्रकाश संश्लेषण")
    assert method == "grapheme_vad_viseme"
    assert len(timeline) >= 2
    v_end, _ = viseme_at_time(timeline, 0.78)
    assert v_end == "SIL"

    _, fallback_method = build_viseme_timeline(wav, text="")
    assert fallback_method == "amplitude_fallback"

    for aid in ("ananya_2d", "arjun_2d"):
        for viseme in ("SIL", "A", "E", "I", "O", "U", "FV", "MBP"):
            frame = render_avatar_frame(320, 360, t_sec=3.55, viseme=viseme, gesture="pointing", avatar_id=aid)
            assert frame.size == (320, 360)

    for vtype in ("title_slide", "formula_card", "concept_diagram", "graph_plot", "summary_board"):
        panel = render_visual_panel(
            800,
            560,
            vtype,
            "प्रकाश संश्लेषण / Photosynthesis",
            {"formula": "6CO2 + 6H2O -> C6H12O6 + 6O2", "steps": ["Light", "ATP", "Glucose"], "items": ["Point 1"]},
        )
        assert panel.size == (800, 560)

    cues = build_caption_cues("Welcome to EduMentorAI physics class.", 0.0, 2.0)
    vtt = render_webvtt(cues)
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.000 -->" in vtt

    seg = RenderSegmentInput(
        title="Newton's Second Law",
        caption_text="Force equals mass times acceleration.",
        visual_type="formula_card",
        visual_payload={"formula": "F = m * a", "items": ["Measured in Newtons (N)"]},
        layout_type="formula_focused",
        avatar_expression="emphasizing",
        avatar_gesture="pointing",
        wav_bytes=wav,
        duration_sec=0.8,
        viseme_timeline=timeline,
        subject_tag="Physics",
    )
    out = compose_video_part(
        [seg], avatar_id="ananya_2d", width=640, height=360, fps=10, temp_dir=tmp_path / "render"
    )
    assert len(out.mp4_bytes) > 5000
    assert b"ftyp" in out.mp4_bytes[:32]
    assert out.thumbnail_png[:8] == b"\x89PNG\r\n\x1a\n"
    assert "WEBVTT" in out.vtt_content
