"""Phase 3 authenticated Media, Local TTS/STT, Avatar, Script & Video-Job API routes."""
from __future__ import annotations

from collections.abc import Iterator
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

from app.ai.avatar.avatar_registry import ensure_default_avatars
from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.stt.whisper_stt_provider import WhisperLocalSTTProvider
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider
from app.ai.tts.tts_service import TTSService
from app.ai.tts.voice_registry import list_voices
from app.ai.video.job_runner import MediaJobRunner, build_and_persist_lesson_script
from app.api.v1.deps import get_current_user
from app.core.config import settings
from app.db.connection import db, get_db
from app.db.models.media import (
    AudioAsset,
    LessonSegment,
    MediaGenerationJob,
    VideoAsset,
)
from app.db.models.teaching import TeachingLesson
from app.db.models.user import User
from app.schemas.media import (
    AudioAssetResponse,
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
    return {"voices": list_voices(language)}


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

    runner = MediaJobRunner(session)
    job, is_dup = await runner.create_or_get_job(
        user_id=current_user.id,
        lesson=lesson,
        voice_id=payload.voice_id,
        avatar_id=payload.avatar_id,
        language=payload.language or lesson.language,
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
    return MediaJobResponse.model_validate(job)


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
    job.status = "queued"
    job.current_stage = "Retrying failed segments"
    job.cancel_requested = False
    await session.commit()
    background_tasks.add_task(_run_job_in_background, job.id, True)
    return MediaJobResponse.model_validate(job)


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
