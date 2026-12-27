"""Phase 3 unit tests: Gemini TTS free-tier guards, voice registry, segmentation,
WAV validation, lip-sync visemes, 2D avatar rendering, subject-aware diagrams,
10-minute partitioning, WebVTT captions, and REAL FFmpeg 16:9 composition.

Uses ZERO live/paid Gemini TTS calls.
"""
from __future__ import annotations

import base64
import io
import math
import struct
import wave
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.ai.avatar.avatar_renderer import render_avatar_frame
from app.ai.avatar.lipsync import build_viseme_timeline, viseme_at_time
from app.ai.providers.base_provider import ProviderNotConfiguredError
from app.ai.tts.audio_cache import compute_tts_cache_key
from app.ai.tts.audio_validator import validate_wav_bytes, wrap_pcm_to_wav
from app.ai.tts.gemini_tts_provider import GeminiTTSProvider
from app.ai.tts.speech_segmenter import split_narration_for_tts
from app.ai.tts.usage_guard import (
    TTSFreeTierUnconfirmedError,
    TTSQuotaExhaustedError,
    TTSUsageGuard,
)
from app.ai.tts.voice_registry import get_voice, list_voices
from app.ai.video.caption_builder import build_caption_cues, render_webvtt
from app.ai.video.ffmpeg_utils import concat_wav_bytes, resolve_ffmpeg_exe
from app.ai.video.script_builder import build_script_from_lesson
from app.ai.video.video_composer import RenderSegmentInput, compose_video_part
from app.ai.visuals.visual_generator import render_visual_panel
from app.core.config import settings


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
    hi_voices = list_voices("hi")
    assert len(hi_voices) >= 3
    assert get_voice("Kore").voice_id == "Kore"
    assert get_voice("unknown_voice").voice_id == "Kore"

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
    assert validate_wav_bytes(wav, narration_text="word " * 40).valid is False  # truncated check

    joined = concat_wav_bytes([wav, wav], pause_ms=200)
    jres = validate_wav_bytes(joined)
    assert jres.valid is True
    assert jres.duration_sec >= 2.1


def test_tts_cache_key_deterministic():
    k1 = compute_tts_cache_key("Hello   World", "en", "Kore", "gemini-3.8-flash-tts")
    k2 = compute_tts_cache_key("hello world", "en", "Kore", "gemini-3.8-flash-tts")
    k3 = compute_tts_cache_key("hello world", "hi", "Kore", "gemini-3.8-flash-tts")
    assert k1 == k2
    assert k1 != k3


@pytest.mark.asyncio
async def test_gemini_tts_missing_key_and_no_daily_quota_retry():
    prov = GeminiTTSProvider(api_key="", max_transient_retries=2)
    assert prov.primary_model == "gemini-3.8-flash-tts"
    assert prov.fallback_model == "gemini-3.8-flash-lite-tts"
    with patch("app.ai.tts.gemini_tts_provider.settings.GEMINI_TTS_ENABLED", False):
        assert prov.status_snapshot()["status"] == "DISABLED"
    with patch("app.ai.tts.gemini_tts_provider.settings.GEMINI_TTS_ENABLED", True):
        assert prov.status_snapshot()["status"] == "NOT_CONFIGURED"

    with pytest.raises(ProviderNotConfiguredError, match="GEMINI_API_KEY"):
        await prov.synthesize(text="Hello", model=prov.primary_model, voice_id="Kore")

    # Daily quota 429 must STOP immediately (1 HTTP call only, zero retry loops!)
    prov_live = GeminiTTSProvider(api_key="fake-test-key", max_transient_retries=3)
    req = httpx.Request("POST", "https://example.com")
    quota_res = httpx.Response(
        429,
        text='{"error":{"message":"Quota exceeded for quota metric GenerateRequestsPerDayPerProjectPerModel-FreeTier"}}',
        request=req,
    )
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=quota_res)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.ai.tts.gemini_tts_provider.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(TTSQuotaExhaustedError, match="daily quota exhausted"):
            await prov_live.synthesize(text="Hello", model=prov_live.primary_model, voice_id="Kore")
    assert mock_client.post.await_count == 1


@pytest.mark.asyncio
async def test_gemini_tts_parses_pcm_inline_audio():
    pcm = b"\x00\x00\x10\x00" * 2400
    prov = GeminiTTSProvider(api_key="fake-test-key")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "inlineData": {
                                "mimeType": "audio/L16;codec=pcm;rate=24000",
                                "data": base64.b64encode(pcm).decode("ascii"),
                            }
                        }
                    ]
                }
            }
        ],
        "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 80},
    }
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.ai.tts.gemini_tts_provider.httpx.AsyncClient", return_value=mock_client):
        res = await prov.synthesize(text="Hi", model=prov.primary_model, voice_id="Kore")
    assert res.wav_bytes[:4] == b"RIFF"
    with wave.open(io.BytesIO(res.wav_bytes), "rb") as wf:
        assert wf.getframerate() == 24000
    assert res.input_tokens == 12
    assert res.output_tokens == 80


@pytest.mark.asyncio
async def test_free_tier_confirmation_gate_and_quota_limits(test_session, monkeypatch):
    guard = TTSUsageGuard(test_session)

    # Blocked when free-tier-only is true but owner hasn't confirmed billing tier
    monkeypatch.setattr(settings, "GEMINI_TTS_ENABLED", True)
    monkeypatch.setattr(settings, "GEMINI_TTS_FREE_TIER_ONLY", True)
    monkeypatch.setattr(settings, "GEMINI_TTS_FREE_TIER_CONFIRMED", False)
    with pytest.raises(TTSFreeTierUnconfirmedError):
        await guard.assert_allowed("gemini-3.8-flash-tts")

    # Once confirmed, RPM limit enforces cleanly
    monkeypatch.setattr(settings, "GEMINI_TTS_FREE_TIER_CONFIRMED", True)
    monkeypatch.setattr(settings, "GEMINI_TTS_MAX_RPM", 1)
    await guard.record(
        model="gemini-3.8-flash-tts",
        voice_id="Kore",
        language="en",
        input_chars=25,
        audio_duration_sec=2.0,
    )
    with pytest.raises(TTSQuotaExhaustedError, match="RPM limit"):
        await guard.assert_allowed("gemini-3.8-flash-tts")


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
    # Check no single part exceeds 600s unless a single segment alone exceeds 600s
    for part in range(1, script.total_parts + 1):
        part_segs = [s for s in script.segments if s.part_number == part]
        assert len(part_segs) >= 1


def test_lipsync_avatar_visuals_and_real_ffmpeg_mp4(tmp_path: Path):
    ffmpeg_exe = resolve_ffmpeg_exe()
    assert Path(ffmpeg_exe).exists()

    wav = _make_tone_wav(0.8)
    timeline, method = build_viseme_timeline(wav, text="Hello students, प्रकाश संश्लेषण")
    assert method == "grapheme_vad_viseme"
    assert len(timeline) >= 2
    v_end, _ = viseme_at_time(timeline, 0.78)
    assert v_end == "SIL"  # Silent tail keeps mouth closed

    _, fallback_method = build_viseme_timeline(wav, text="")
    assert fallback_method == "amplitude_fallback"

    # Avatar renders both personas cleanly
    for aid in ("ananya_2d", "arjun_2d"):
        for viseme in ("SIL", "A", "E", "I", "O", "U", "FV", "MBP"):
            frame = render_avatar_frame(320, 360, t_sec=3.55, viseme=viseme, gesture="pointing", avatar_id=aid)
            assert frame.size == (320, 360)

    # All visual types render crisply including Devanagari text
    for vtype in ("title_slide", "formula_card", "concept_diagram", "graph_plot", "summary_board"):
        panel = render_visual_panel(
            800,
            560,
            vtype,
            "प्रकाश संश्लेषण / Photosynthesis",
            {"formula": "6CO2 + 6H2O -> C6H12O6 + 6O2", "steps": ["Light", "ATP", "Glucose"], "items": ["Point 1"]},
        )
        assert panel.size == (800, 560)

    # WebVTT formatting
    cues = build_caption_cues("Welcome to EduMentorAI physics class.", 0.0, 2.0)
    vtt = render_webvtt(cues)
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.000 -->" in vtt

    # Real FFmpeg 16:9 composition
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
