"""Phase 3 end-to-end integration test:
Lesson -> Script -> Mocked Gemini TTS (with audio caching!) -> Local 2D Avatar ->
Diagram PNG -> Real FFmpeg 16:9 MP4 + WebVTT on D:\\EduMentorAI\\ ->
Range-capable authenticated streaming -> Cross-student isolation -> Full cleanup.

ZERO paid API calls made.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base_provider import ProviderResponse, ProviderUsage
from app.ai.providers.nvidia_provider import NvidiaProvider
from app.ai.tts.audio_validator import wrap_pcm_to_wav
from app.ai.tts.gemini_tts_provider import GeminiTTSProvider, GeminiTTSResult
from app.ai.video.job_runner import MediaJobRunner
from app.core.config import settings
from app.db.models.media import AudioAsset, LessonSegment, VideoAsset
from app.services.storage.local_adapter import LocalStorageAdapter


def _make_speech_wav(duration_sec: float = 0.6, sample_rate: int = 24000) -> bytes:
    n = int(sample_rate * duration_sec)
    buf = bytearray()
    for i in range(n):
        t = i / sample_rate
        val = int(10000 * math.sin(2 * math.pi * 240.0 * t)) if t < duration_sec * 0.85 else 0
        buf.extend(struct.pack("<h", val))
    return wrap_pcm_to_wav(bytes(buf), sample_rate=sample_rate)


async def _signup_and_onboard(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Phase 3 Learner",
            "email": email,
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    ob = await client.post(
        "/api/v1/students/profile",
        headers={"Authorization": f"Bearer {token}"},
        json={"education_level": "others"},
    )
    assert ob.status_code == 201, ob.text
    return token


@pytest.mark.asyncio
async def test_phase3_media_pipeline_streaming_caching_and_isolation(
    client: AsyncClient, test_session: AsyncSession, monkeypatch
):
    # Enable free-tier-confirmed flag ONLY inside this mocked test
    monkeypatch.setattr(settings, "GEMINI_TTS_ENABLED", True)
    monkeypatch.setattr(settings, "GEMINI_TTS_FREE_TIER_ONLY", True)
    monkeypatch.setattr(settings, "GEMINI_TTS_FREE_TIER_CONFIRMED", True)
    monkeypatch.setattr(settings, "VIDEO_WIDTH", 640)
    monkeypatch.setattr(settings, "VIDEO_HEIGHT", 360)
    monkeypatch.setattr(settings, "VIDEO_FPS", 8)

    fake_lesson_json = json.dumps(
        {
            "lesson_title": "Ohm's Law",
            "learning_objectives": ["Understand V = I * R"],
            "prerequisite_knowledge": [],
            "introduction": "Voltage equals current times resistance.",
            "main_concepts": [{"title": "Formula", "explanation": "V = I * R"}],
            "step_by_step_explanations": [],
            "examples": [],
            "real_world_applications": [],
            "common_mistakes": [],
            "knowledge_check_questions": [],
            "summary": ["V = I * R relates voltage, current, and resistance."],
            "suggested_next_topic": "Power",
        }
    )

    async def fake_nvidia_generate(self, *args, **kwargs):
        return ProviderResponse(
            text=fake_lesson_json,
            model="nvidia/nemotron-3-ultra-550b-a55b",
            provider="nvidia",
            usage=ProviderUsage(input_tokens=50, output_tokens=80),
        )

    tts_calls = 0

    async def fake_tts_synthesize(self, *, text: str, model: str, voice_id: str, style_hint: str = ""):
        nonlocal tts_calls
        tts_calls += 1
        # Realistic speech duration proportional to word count so truncation guard passes
        dur = max(0.8, min(4.0, len(text.split()) * 0.16))
        return GeminiTTSResult(
            wav_bytes=_make_speech_wav(dur),
            model=model,
            voice_id=voice_id,
            sample_rate=24000,
            input_tokens=10,
            output_tokens=40,
        )

    monkeypatch.setattr(NvidiaProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(NvidiaProvider, "generate", fake_nvidia_generate)
    monkeypatch.setattr(GeminiTTSProvider, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(GeminiTTSProvider, "synthesize", fake_tts_synthesize)

    token_a = await _signup_and_onboard(client, "phase3_a@example.com")
    token_b = await _signup_and_onboard(client, "phase3_b@example.com")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Unauthorized access blocked
    assert (await client.get("/api/v1/teaching/tts/status")).status_code == 401

    # 2. TTS status, voices & avatar configs
    tstat = await client.get("/api/v1/teaching/tts/status", headers=hdr_a)
    assert tstat.status_code == 200
    assert tstat.json()["primary_model"] == "gemini-3.8-flash-tts"
    assert tstat.json()["fallback_model"] == "gemini-3.8-flash-lite-tts"

    voices = await client.get("/api/v1/teaching/tts/voices?language=hi", headers=hdr_a)
    assert voices.status_code == 200
    assert len(voices.json()["voices"]) >= 3

    avatars = await client.get("/api/v1/teaching/avatar/configs", headers=hdr_a)
    assert avatars.status_code == 200
    assert {a["id"] for a in avatars.json()} >= {"ananya_2d", "arjun_2d"}

    # 3. Generate Phase 2 lesson & build Phase 3 teaching script
    lres = await client.post(
        "/api/v1/teaching/topics/lesson",
        headers=hdr_a,
        json={"topic": "Ohm's Law", "mode": "basic_overview", "language": "en"},
    )
    assert lres.status_code == 200, lres.text
    lesson_id = lres.json()["data"]["lesson_id"]

    sres = await client.post(f"/api/v1/teaching/lessons/{lesson_id}/script", headers=hdr_a)
    assert sres.status_code == 200, sres.text
    segs = sres.json()
    assert len(segs) == 3  # title_slide, formula_card, summary_board

    # 4. Run job deterministically using MediaJobRunner & verify duplicate-job guard
    adapter = LocalStorageAdapter(root_path=settings.LOCAL_STORAGE_ROOT)
    created_keys: list[str] = []
    try:
        from app.db.models.teaching import TeachingLesson

        lesson_row = (
            await test_session.execute(select(TeachingLesson).where(TeachingLesson.id == UUID(lesson_id)))
        ).scalar_one()
        runner = MediaJobRunner(test_session)
        job, is_dup = await runner.create_or_get_job(
            user_id=lesson_row.user_id,
            lesson=lesson_row,
            voice_id="Kore",
            avatar_id="ananya_2d",
            language="en",
        )
        assert is_dup is False

        # Duplicate active job returns same job ID
        dup_job, is_dup2 = await runner.create_or_get_job(
            user_id=lesson_row.user_id,
            lesson=lesson_row,
            voice_id="Kore",
            avatar_id="ananya_2d",
            language="en",
        )
        assert is_dup2 is True
        assert dup_job.id == job.id

        finished = await runner.run_job(job.id)
        await test_session.commit()
        assert finished.status == "completed", finished.error_message
        assert finished.progress_pct == 100
        assert len(finished.output_video_ids_json) == 1
        assert tts_calls == 3

        # Collect generated D:\ keys for cleanup
        for v in (await test_session.execute(select(VideoAsset))).scalars().all():
            created_keys.extend(
                [k for k in (v.video_storage_key, v.caption_storage_key, v.thumbnail_storage_key) if k]
            )
            assert not v.video_storage_key.startswith("D:")
        for a in (await test_session.execute(select(AudioAsset))).scalars().all():
            created_keys.append(a.storage_key)
        for seg in (await test_session.execute(select(LessonSegment))).scalars().all():
            if seg.diagram_storage_key:
                created_keys.append(seg.diagram_storage_key)

        vid_id = finished.output_video_ids_json[0]
        audio_id = str(
            (await test_session.execute(select(AudioAsset.id).limit(1))).scalar_one()
        )

        # 5. Range-capable video streaming, captions, thumbnail & audio streaming
        range_res = await client.get(
            f"/api/v1/teaching/media/video/{vid_id}",
            headers={**hdr_a, "Range": "bytes=0-255"},
        )
        assert range_res.status_code == 206
        assert len(range_res.content) == 256
        assert range_res.headers["content-range"].startswith("bytes 0-255/")

        cap_res = await client.get(
            f"/api/v1/teaching/media/video/{vid_id}/captions", headers=hdr_a
        )
        assert cap_res.status_code == 200
        assert cap_res.text.startswith("WEBVTT")

        thumb_res = await client.get(
            f"/api/v1/teaching/media/video/{vid_id}/thumbnail", headers=hdr_a
        )
        assert thumb_res.status_code == 200
        assert thumb_res.content[:8] == b"\x89PNG\r\n\x1a\n"

        aud_res = await client.get(f"/api/v1/teaching/media/audio/{audio_id}", headers=hdr_a)
        assert aud_res.status_code == 200
        assert aud_res.content[:4] == b"RIFF"

        # 6. Cross-student isolation: Student B gets 404 everywhere
        assert (await client.get(f"/api/v1/teaching/video-jobs/{job.id}", headers=hdr_b)).status_code == 404
        assert (await client.get(f"/api/v1/teaching/media/video/{vid_id}", headers=hdr_b)).status_code == 404
        assert (await client.get(f"/api/v1/teaching/media/audio/{audio_id}", headers=hdr_b)).status_code == 404
        assert (await client.get(f"/api/v1/teaching/media/video/{vid_id}/captions", headers=hdr_b)).status_code == 404

        # 7. Cache hit check: re-synthesizing exact same segment hits cache (zero extra calls!)
        calls_before = tts_calls
        preview = await client.post(
            "/api/v1/teaching/tts/preview",
            headers=hdr_a,
            json={"text": segs[0]["narration_text"], "voice_id": "Kore", "language": "en"},
        )
        assert preview.status_code == 200
        assert tts_calls == calls_before

        usage = await client.get("/api/v1/teaching/tts/usage", headers=hdr_a)
        assert usage.status_code == 200
        assert usage.json()["cache_hits"] >= 1
    finally:
        for key in set(created_keys):
            try:
                _, path = adapter._resolve_key(key)
                if path.exists():
                    Path(path).unlink(missing_ok=True)
            except Exception:
                pass
