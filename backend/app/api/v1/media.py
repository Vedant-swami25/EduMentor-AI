"""Phase 3 authenticated Media, Local TTS/STT, Avatar, Script & Video-Job API routes."""
from __future__ import annotations

import hashlib
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.avatar.avatar_registry import (
    ensure_default_avatars,
    select_teacher_for_lesson,
)
from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.stt.whisper_stt_provider import WhisperLocalSTTProvider
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider
from app.ai.tts.tts_service import TTSService
from app.ai.tts.voice_registry import (
    get_language_voice_config,
    list_voices,
    validate_voice_for_language,
)
from app.ai.video.auto_script_generator import (
    AutoScriptGenerationError,
    auto_script_to_lesson_json,
    auto_script_to_teaching_script,
    generate_auto_video_script,
    persist_auto_video_checkpoints,
)
from app.ai.video.job_runner import (
    ACTIVE_JOB_STATUSES,
    MediaJobRunner,
    build_and_persist_lesson_script,
    persist_teaching_script_segments,
)
from app.api.v1.deps import get_current_user
from app.core.config import settings
from app.db.connection import db, get_db
from app.db.models.media import (
    AudioAsset,
    LessonSegment,
    MediaGenerationJob,
    VideoAsset,
)
from app.db.models.student_profile import StudentProfile
from app.db.models.teaching import TeachingLesson
from app.db.models.user import User
from app.schemas.media import (
    AudioAssetResponse,
    AutoGenerateVideoRequest,
    AutoGenerateVideoResponse,
    AvatarConfigResponse,
    CreateVideoJobRequest,
    LessonSegmentResponse,
    MediaJobResponse,
    TTSPreviewRequest,
    VideoAssetResponse,
)
from app.services.storage.factory import get_storage_service

router = APIRouter(prefix="/teaching", tags=["teaching-media"])


def _stream_and_close(stream) -> Iterator[bytes]:
    try:
        while True:
            chunk = stream.read(64 * 1024)
            if not chunk:
                break
            yield chunk
    finally:
        stream.close()


async def _run_job_in_background(job_id: UUID, only_failed: bool = False) -> None:
    if not db.is_connected:
        return
    async with db.session_factory() as session:
        try:
            runner = MediaJobRunner(session)
            await runner.run_job(job_id, only_failed_segments=only_failed)
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ─── Local TTS Status, Voices, Usage & Preview ────────

@router.get("/tts/status")
async def get_tts_status(
    _current_user: User = Depends(get_current_user),
) -> dict:
    return MithiLocalTTSProvider().status_snapshot()


@router.get("/tts/voices")
async def get_tts_voices(
    language: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> dict:
    payload: dict = {"voices": list_voices(language)}
    if language:
        payload["language_config"] = get_language_voice_config(language)
    return payload


@router.get("/tts/usage")
async def get_tts_usage(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    total_assets = (
        await session.execute(
            select(func.count(AudioAsset.id)).where(AudioAsset.user_id == current_user.id)
        )
    ).scalar_one()
    return {
        "provider": "local",
        "model": settings.TTS_MODEL,
        "local_inference": True,
        "audio_assets_count": int(total_assets or 0),
    }


@router.post("/tts/preview", response_model=AudioAssetResponse)
async def preview_tts_voice(
    payload: TTSPreviewRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AudioAssetResponse:
    service = TTSService(session)
    try:
        asset = await service.synthesize_segment(
            user_id=current_user.id,
            text=payload.text,
            language=payload.language,
            voice_id=payload.voice_id,
        )
        return AudioAssetResponse.model_validate(asset)
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


# ─── Local STT Status & Transcription ─────────────────

_ALLOWED_AUDIO_EXTS = frozenset({".wav", ".webm", ".ogg", ".mp3", ".m4a", ".mp4", ".flac"})


@router.get("/stt/status")
async def get_stt_status(
    _current_user: User = Depends(get_current_user),
) -> dict:
    return WhisperLocalSTTProvider().status_snapshot()


@router.post("/stt/transcribe")
async def transcribe_student_audio(
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None),
    _current_user: User = Depends(get_current_user),
) -> dict:
    filename = file.filename or "recording.webm"
    ext = Path(filename).suffix.lower()
    if ext and ext not in _ALLOWED_AUDIO_EXTS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported audio format. Please record using WAV, WebM, OGG, MP3, or M4A.",
        )

    max_bytes = max(1, settings.STT_MAX_UPLOAD_MB) * 1024 * 1024
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio recording exceeds maximum size ({settings.STT_MAX_UPLOAD_MB} MB).",
        )
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio recording is empty.",
        )

    provider = WhisperLocalSTTProvider()
    if not provider.is_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local speech recognition model is not available.",
        )

    try:
        result = await provider.transcribe(
            raw,
            filename=filename,
            language_hint=language_hint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Speech transcription failed: {exc}",
        ) from exc

    return {
        "text": result.text,
        "language": result.language,
        "language_probability": result.language_probability,
        "duration_sec": result.duration_sec,
        "latency_ms": result.latency_ms,
        "is_silent": result.is_silent,
        "segments": result.segments,
    }


# ─── Avatar Configurations ────────────────────────────

@router.get("/avatar/configs", response_model=list[AvatarConfigResponse])
async def list_avatar_configs(
    _current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[AvatarConfigResponse]:
    rows = await ensure_default_avatars(session)
    return [AvatarConfigResponse.model_validate(r) for r in rows]


# ─── Structured Teaching Script & Segments ────────────

@router.post("/lessons/{lesson_id}/script", response_model=list[LessonSegmentResponse])
async def generate_lesson_script(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[LessonSegmentResponse]:
    lesson = (
        await session.execute(
            select(TeachingLesson).where(
                TeachingLesson.id == lesson_id,
                TeachingLesson.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    _, rows = await build_and_persist_lesson_script(session, lesson)
    return [LessonSegmentResponse.model_validate(r) for r in rows]


@router.get("/lessons/{lesson_id}/segments", response_model=list[LessonSegmentResponse])
async def get_lesson_segments(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[LessonSegmentResponse]:
    rows = (
        await session.execute(
            select(LessonSegment)
            .where(
                LessonSegment.lesson_id == lesson_id,
                LessonSegment.user_id == current_user.id,
            )
            .order_by(LessonSegment.order_idx)
        )
    ).scalars().all()
    return [LessonSegmentResponse.model_validate(r) for r in rows]


def _parse_class_level(raw_edu_level: object) -> int | None:
    if raw_edu_level is None:
        return None
    val = getattr(raw_edu_level, "value", raw_edu_level)
    text = str(val or "")
    digits = "".join(ch for ch in text if ch.isdigit())
    if digits:
        n = int(digits)
        if 1 <= n <= 12:
            return n
    return None


async def _estimate_video_duration_sec(
    session: AsyncSession, user_id: UUID
) -> tuple[int, str]:
    """Compute realistic video generation estimate from recent completed jobs."""
    rows = (
        await session.execute(
            select(MediaGenerationJob.metrics_json)
            .where(
                MediaGenerationJob.user_id == user_id,
                MediaGenerationJob.status == "completed",
            )
            .order_by(MediaGenerationJob.updated_at.desc())
            .limit(10)
        )
    ).scalars().all()
    samples: list[float] = []
    for m in rows:
        if isinstance(m, dict):
            sec = m.get("total_wall_sec") or m.get("render_wall_sec")
            if isinstance(sec, int | float) and 5.0 <= float(sec) <= 900.0:
                samples.append(float(sec))
    if samples:
        samples.sort()
        median = samples[len(samples) // 2]
        # Add brief allowance for script planning when only render_wall_sec was saved
        return max(30, min(360, int(round(median + 12)))), "historical"
    return 120, "approximate"


def _enrich_job_response(
    job: MediaGenerationJob,
    est_total_sec: int,
    estimate_source: str,
    *,
    is_duplicate: bool = False,
) -> MediaJobResponse:
    resp = MediaJobResponse.model_validate(job)
    resp.is_duplicate = is_duplicate
    resp.estimated_total_sec = est_total_sec
    resp.estimate_source = estimate_source
    if job.status in {"completed", "failed", "cancelled"}:
        resp.estimated_remaining_sec = 0
        return resp
    now = datetime.now(timezone.utc)
    started = job.created_at or now
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    elapsed = max(0.0, (now - started).total_seconds())
    pct = max(0, min(99, int(job.progress_pct or 0)))
    if pct >= 20 and elapsed >= 8.0:
        projected_total = elapsed / (pct / 100.0)
        blended_total = 0.55 * projected_total + 0.45 * est_total_sec
        resp.estimated_remaining_sec = max(0, int(round(blended_total - elapsed)))
    else:
        resp.estimated_remaining_sec = max(0, int(round(est_total_sec - elapsed)))
    return resp


async def _run_auto_video_background(
    job_id: UUID,
    lesson_id: UUID,
    topic: str,
    class_level: int | None,
    board: str | None,
    subject: str | None,
    language: str,
) -> None:
    """Background task: generate video script + checkpoints, then run TTS/avatar/FFmpeg."""
    if not db.is_connected:
        return
    async with db.session_factory() as session:
        try:
            job = (
                await session.execute(
                    select(MediaGenerationJob).where(MediaGenerationJob.id == job_id)
                )
            ).scalar_one_or_none()
            lesson = (
                await session.execute(
                    select(TeachingLesson).where(TeachingLesson.id == lesson_id)
                )
            ).scalar_one_or_none()
            if job is None or lesson is None or job.cancel_requested:
                return

            job.status = "planning"
            job.progress_pct = 8
            job.current_stage = "Understanding the topic"
            await session.commit()

            try:
                auto_script = await generate_auto_video_script(
                    topic=topic,
                    class_level=class_level,
                    board=board,
                    subject=subject,
                    language=language,
                )
            except AutoScriptGenerationError as exc:
                job.status = "failed"
                job.current_stage = "We couldn't finish creating this video lesson."
                job.error_code = exc.error_code
                job.error_message = str(exc)[:450]
                await session.commit()
                return

            if job.cancel_requested:
                job.status = "cancelled"
                job.current_stage = "Cancelled"
                await session.commit()
                return

            lesson.lesson_json = auto_script_to_lesson_json(auto_script)
            teaching_script = auto_script_to_teaching_script(
                auto_script,
                language=language,
                max_part_seconds=settings.VIDEO_MAX_SEGMENT_SECONDS,
            )
            seg_rows = await persist_teaching_script_segments(session, lesson, teaching_script)
            await persist_auto_video_checkpoints(
                session,
                lesson,
                auto_script,
                seg_rows,
                class_level=class_level,
            )
            job.total_segments = len(seg_rows)
            job.progress_pct = 20
            job.current_stage = "Creating your teacher's explanation"
            await session.commit()

            runner = MediaJobRunner(session)
            await runner.run_job(job.id, only_failed_segments=False)
            await session.commit()
        except Exception as exc:
            await session.rollback()
            async with db.session_factory() as err_session:
                job = (
                    await err_session.execute(
                        select(MediaGenerationJob).where(MediaGenerationJob.id == job_id)
                    )
                ).scalar_one_or_none()
                if job is not None:
                    job.status = "failed"
                    job.current_stage = "We couldn't finish creating this video lesson."
                    job.error_code = type(exc).__name__.upper()
                    job.error_message = "We couldn't finish creating this video lesson right now. Please try again."
                    await err_session.commit()


@router.post(
    "/videos/auto-generate",
    response_model=AutoGenerateVideoResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def auto_generate_topic_video(
    payload: AutoGenerateVideoRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> AutoGenerateVideoResponse:
    """Non-blocking one-click topic-based video generation (returns 202 immediately).

    Starts script generation, voice narration, avatar rendering, and FFmpeg composition
    in a background task so structured notes generation can run truly in parallel.
    """
    profile = (
        await session.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        )
    ).scalar_one_or_none()

    resolved_class = payload.class_level
    if resolved_class is None and profile is not None:
        resolved_class = _parse_class_level(profile.education_level)

    resolved_board = (payload.board or "").strip() or None
    if resolved_board is None and profile is not None and profile.board is not None:
        resolved_board = getattr(profile.board, "value", str(profile.board))

    resolved_lang = (payload.language or "").strip().lower() or None
    if resolved_lang is None and profile is not None:
        resolved_lang = (profile.preferred_language or "en").lower()
    if resolved_lang not in {"en", "hi", "hinglish", "mr"}:
        resolved_lang = "en"

    clean_topic = payload.topic.strip()
    if len(clean_topic) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a topic to generate a video lesson.",
        )

    await ensure_default_avatars(session)
    chosen_avatar = select_teacher_for_lesson(
        subject=payload.subject,
        topic=clean_topic,
        preferred_avatar_id=payload.avatar_id,
    )
    try:
        resolved_voice = validate_voice_for_language(payload.voice_id, resolved_lang).voice_id
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    req_raw = (
        f"auto|{current_user.id}|{clean_topic.lower()}|{resolved_class or ''}|"
        f"{resolved_board or ''}|{resolved_lang}|{resolved_voice}|{chosen_avatar.id}"
    )
    req_key = hashlib.sha256(req_raw.encode("utf-8")).hexdigest()

    est_total, est_source = await _estimate_video_duration_sec(session, current_user.id)

    # Deduplicate active identical auto-video requests
    existing = (
        await session.execute(
            select(MediaGenerationJob)
            .where(
                MediaGenerationJob.user_id == current_user.id,
                MediaGenerationJob.request_key == req_key,
                MediaGenerationJob.status.in_(list(ACTIVE_JOB_STATUSES)),
            )
            .order_by(MediaGenerationJob.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing is not None:
        job_resp = _enrich_job_response(existing, est_total, est_source, is_duplicate=True)
        return AutoGenerateVideoResponse(
            lesson_id=existing.lesson_id,
            topic=clean_topic,
            lesson_title=clean_topic,
            language=resolved_lang,
            complexity="normal",
            is_broad_topic=False,
            suggested_subtopics=[],
            estimated_duration_sec=float(est_total),
            segment_count=existing.total_segments or 0,
            job=job_resp,
        )

    lesson = TeachingLesson(
        user_id=current_user.id,
        topic=clean_topic,
        mode="basic_overview",
        language=resolved_lang,
        answer_source="general_knowledge",
        lesson_json={"lesson_title": clean_topic, "_video_pending": True},
        sources_json=[],
        providers_used_json=["auto_video"],
        grounded=False,
        completed=False,
    )
    session.add(lesson)
    await session.flush()

    job = MediaGenerationJob(
        user_id=current_user.id,
        lesson_id=lesson.id,
        request_key=req_key,
        status="planning",
        progress_pct=5,
        current_stage="Preparing your lesson",
        voice_id=resolved_voice,
        avatar_id=chosen_avatar.id,
        language=resolved_lang,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)

    background_tasks.add_task(
        _run_auto_video_background,
        job.id,
        lesson.id,
        clean_topic,
        resolved_class,
        resolved_board,
        payload.subject,
        resolved_lang,
    )

    job_resp = _enrich_job_response(job, est_total, est_source, is_duplicate=False)
    return AutoGenerateVideoResponse(
        lesson_id=lesson.id,
        topic=clean_topic,
        lesson_title=clean_topic,
        language=resolved_lang,
        complexity="normal",
        is_broad_topic=False,
        suggested_subtopics=[],
        estimated_duration_sec=float(est_total),
        segment_count=0,
        job=job_resp,
    )


# ─── Video Generation Background Jobs ─────────────────

@router.post("/video-jobs", response_model=MediaJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_video_job(
    payload: CreateVideoJobRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MediaJobResponse:
    lesson = (
        await session.execute(
            select(TeachingLesson).where(
                TeachingLesson.id == payload.lesson_id,
                TeachingLesson.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")

    resolved_lang = payload.language or lesson.language
    try:
        resolved_voice = validate_voice_for_language(payload.voice_id, resolved_lang).voice_id
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    runner = MediaJobRunner(session)
    job, is_dup = await runner.create_or_get_job(
        user_id=current_user.id,
        lesson=lesson,
        voice_id=resolved_voice,
        avatar_id=payload.avatar_id,
        language=resolved_lang,
    )
    if not is_dup:
        await session.commit()
        background_tasks.add_task(_run_job_in_background, job.id, False)

    resp = MediaJobResponse.model_validate(job)
    resp.is_duplicate = is_dup
    return resp


@router.get("/video-jobs", response_model=list[MediaJobResponse])
async def list_video_jobs(
    lesson_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[MediaJobResponse]:
    stmt = select(MediaGenerationJob).where(MediaGenerationJob.user_id == current_user.id)
    if lesson_id is not None:
        stmt = stmt.where(MediaGenerationJob.lesson_id == lesson_id)
    stmt = stmt.order_by(MediaGenerationJob.created_at.desc()).limit(30)
    rows = (await session.execute(stmt)).scalars().all()
    return [MediaJobResponse.model_validate(r) for r in rows]


@router.get("/video-jobs/{job_id}", response_model=MediaJobResponse)
async def get_video_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MediaJobResponse:
    job = (
        await session.execute(
            select(MediaGenerationJob).where(
                MediaGenerationJob.id == job_id,
                MediaGenerationJob.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    est_total, est_source = await _estimate_video_duration_sec(session, current_user.id)
    return _enrich_job_response(job, est_total, est_source)


@router.delete("/video-jobs/{job_id}", response_model=MediaJobResponse)
async def cancel_video_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MediaJobResponse:
    job = (
        await session.execute(
            select(MediaGenerationJob).where(
                MediaGenerationJob.id == job_id,
                MediaGenerationJob.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    job.cancel_requested = True
    if job.status == "queued":
        job.status = "cancelled"
        job.current_stage = "Cancelled"
    await session.flush()
    return MediaJobResponse.model_validate(job)


@router.post("/video-jobs/{job_id}/retry-failed", response_model=MediaJobResponse)
async def retry_failed_job_segments(
    job_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MediaJobResponse:
    job = (
        await session.execute(
            select(MediaGenerationJob).where(
                MediaGenerationJob.id == job_id,
                MediaGenerationJob.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if job.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed jobs can retry failed segments.",
        )
    job.cancel_requested = False
    if (job.total_segments or 0) == 0:
        lesson = (
            await session.execute(
                select(TeachingLesson).where(TeachingLesson.id == job.lesson_id)
            )
        ).scalar_one_or_none()
        profile = (
            await session.execute(
                select(StudentProfile).where(StudentProfile.user_id == current_user.id)
            )
        ).scalar_one_or_none()
        job.status = "planning"
        job.progress_pct = 5
        job.current_stage = "Preparing your lesson"
        job.error_message = None
        job.error_code = None
        await session.commit()
        if lesson is not None:
            background_tasks.add_task(
                _run_auto_video_background,
                job.id,
                lesson.id,
                lesson.topic,
                _parse_class_level(profile.education_level) if profile else None,
                getattr(profile.board, "value", None) if (profile and profile.board) else None,
                None,
                job.language,
            )
    else:
        job.status = "queued"
        job.current_stage = "Retrying video lesson"
        job.error_message = None
        job.error_code = None
        await session.commit()
        background_tasks.add_task(_run_job_in_background, job.id, True)
    est_total, est_source = await _estimate_video_duration_sec(session, current_user.id)
    return _enrich_job_response(job, est_total, est_source)


# ─── Authenticated Media Listing & Streaming ──────────

@router.get("/media/lessons/{lesson_id}")
async def list_lesson_media(
    lesson_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    videos = (
        await session.execute(
            select(VideoAsset)
            .where(VideoAsset.lesson_id == lesson_id, VideoAsset.user_id == current_user.id)
            .order_by(VideoAsset.part_number)
        )
    ).scalars().all()
    audios = (
        await session.execute(
            select(AudioAsset)
            .where(AudioAsset.lesson_id == lesson_id, AudioAsset.user_id == current_user.id)
            .order_by(AudioAsset.created_at)
        )
    ).scalars().all()
    video_items = []
    for v in videos:
        item = VideoAssetResponse.model_validate(v)
        item.has_captions = bool(v.caption_storage_key)
        item.has_thumbnail = bool(v.thumbnail_storage_key)
        video_items.append(item)
    return {
        "videos": [v.model_dump() for v in video_items],
        "audios": [AudioAssetResponse.model_validate(a).model_dump() for a in audios],
    }


@router.get("/media/audio/{asset_id}")
async def stream_audio_asset(
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    asset = (
        await session.execute(
            select(AudioAsset).where(
                AudioAsset.id == asset_id, AudioAsset.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio asset not found.")
    storage = get_storage_service()
    stream = await storage.get_file(asset.storage_key)
    if stream is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file unavailable.")
    return StreamingResponse(
        _stream_and_close(stream),
        media_type=asset.mime_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"},
    )


def _stream_byte_range(stream, start: int, length: int, chunk_size: int = 64 * 1024) -> Iterator[bytes]:
    """Stream exact byte ranges directly from disk without buffering entire MP4 in RAM."""
    remaining = length
    try:
        stream.seek(start)
        while remaining > 0:
            to_read = min(chunk_size, remaining)
            chunk = stream.read(to_read)
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        stream.close()


@router.get("/media/video/{asset_id}")
async def stream_video_asset(
    asset_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Authenticated disk-backed HTTP Range MP4 streaming (constant memory footprint)."""
    asset = (
        await session.execute(
            select(VideoAsset).where(
                VideoAsset.id == asset_id, VideoAsset.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video asset not found.")
    storage = get_storage_service()
    info = await storage.get_file_info(asset.video_storage_key)
    stream = await storage.get_file(asset.video_storage_key)
    if stream is None or info is None or info.size <= 0:
        if stream is not None:
            stream.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video file unavailable.")

    total = int(info.size)
    range_hdr = request.headers.get("range")
    base_headers = {
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, max-age=3600",
    }

    if range_hdr and range_hdr.startswith("bytes="):
        spec = range_hdr.replace("bytes=", "", 1).split(",", 1)[0].strip()
        start_str, sep, end_str = spec.partition("-")
        if not sep:
            stream.close()
            return Response(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE)
        try:
            if not start_str and end_str:
                suffix = int(end_str)
                if suffix <= 0:
                    raise ValueError("Invalid suffix length")
                start = max(0, total - suffix)
                end = total - 1
            else:
                start = int(start_str) if start_str else 0
                end = int(end_str) if end_str else total - 1
            if start < 0 or end < start or start >= total:
                raise ValueError("Range out of bounds")
            end = min(end, total - 1)
        except ValueError:
            stream.close()
            return Response(
                status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
                headers={"Content-Range": f"bytes */{total}"},
            )
        length = end - start + 1
        return StreamingResponse(
            _stream_byte_range(stream, start, length),
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            media_type=asset.mime_type,
            headers={
                **base_headers,
                "Content-Range": f"bytes {start}-{end}/{total}",
                "Content-Length": str(length),
            },
        )

    return StreamingResponse(
        _stream_byte_range(stream, 0, total),
        media_type=asset.mime_type,
        headers={**base_headers, "Content-Length": str(total)},
    )


@router.get("/media/video/{asset_id}/captions")
async def get_video_captions(
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    asset = (
        await session.execute(
            select(VideoAsset).where(
                VideoAsset.id == asset_id, VideoAsset.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if asset is None or not asset.caption_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Captions not found.")
    storage = get_storage_service()
    stream = await storage.get_file(asset.caption_storage_key)
    if stream is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Captions file missing.")
    return StreamingResponse(
        _stream_and_close(stream),
        media_type="text/vtt; charset=utf-8",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/media/video/{asset_id}/thumbnail")
async def get_video_thumbnail(
    asset_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    asset = (
        await session.execute(
            select(VideoAsset).where(
                VideoAsset.id == asset_id, VideoAsset.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if asset is None or not asset.thumbnail_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thumbnail not found.")
    storage = get_storage_service()
    stream = await storage.get_file(asset.thumbnail_storage_key)
    if stream is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thumbnail file missing.")
    return StreamingResponse(
        _stream_and_close(stream),
        media_type="image/png",
        headers={"X-Content-Type-Options": "nosniff"},
    )
