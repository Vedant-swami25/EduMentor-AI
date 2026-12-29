"""Persistent background job runner for Phase 3 lesson -> TTS -> avatar -> FFmpeg video.

Guarantees:
- Duplicate job prevention via stable SHA-256 ``request_key``.
- Safe per-segment failure tracking and retry.
- Temporary files strictly inside ``<LOCAL_STORAGE_ROOT>/processing/temporary_files/``.
- Uses local self-hosted Mithi v1 Edge TTS (zero external audio APIs).
"""
from __future__ import annotations

import hashlib
import io
import shutil
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.avatar.avatar_registry import (
    ensure_default_avatars,
    select_teacher_for_lesson,
)
from app.ai.providers.base_provider import ProviderError, ProviderNotConfiguredError
from app.ai.tts.mithi_tts_provider import MithiLocalTTSProvider
from app.ai.tts.tts_service import TTSService
from app.ai.video.script_builder import TeachingScript, build_script_from_lesson
from app.ai.video.video_composer import RenderSegmentInput, compose_video_part
from app.ai.visuals.visual_generator import render_visual_panel
from app.core.config import settings
from app.core.logging import get_logger
from app.db.models.media import (
    AudioAsset,
    LessonSegment,
    MediaGenerationJob,
    VideoAsset,
)
from app.db.models.teaching import TeachingLesson
from app.db.repositories.learning_events import LearningEventRepository
from app.services.storage.factory import get_storage_service
from app.services.storage.interface import StorageService
from app.services.storage.paths import build_generated_key

logger = get_logger("media_job_runner")

STALE_JOB_TIMEOUT_SECONDS = 600  # 10 min safety TTL prevents forever-stuck queued jobs

ACTIVE_JOB_STATUSES = frozenset(
    {
        "queued",
        "planning",
        "script_generation",
        "audio_generation",
        "avatar_rendering",
        "video_composition",
    }
)


def _is_job_stale(job: MediaGenerationJob, max_age_sec: int = STALE_JOB_TIMEOUT_SECONDS) -> bool:
    if job.status not in ACTIVE_JOB_STATUSES:
        return False
    ref = job.updated_at or job.created_at
    if ref is None:
        return False
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - ref > timedelta(seconds=max_age_sec)


def compute_job_request_key(
    lesson_id: UUID, voice_id: str, avatar_id: str, language: str
) -> str:
    raw = f"{lesson_id}|{voice_id}|{avatar_id}|{language.lower().strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def persist_teaching_script_segments(
    session: AsyncSession,
    lesson: TeachingLesson,
    script: TeachingScript,
) -> list[LessonSegment]:
    """Replace and persist ``LessonSegment`` rows from a validated ``TeachingScript``."""
    await session.execute(
        delete(LessonSegment).where(LessonSegment.lesson_id == lesson.id)
    )
    await session.flush()

    rows: list[LessonSegment] = []
    for spec in script.segments:
        row = LessonSegment(
            lesson_id=lesson.id,
            user_id=lesson.user_id,
            order_idx=spec.order_idx,
            part_number=spec.part_number,
            title=spec.title,
            narration_text=spec.narration_text,
            caption_text=spec.caption_text,
            visual_type=spec.visual_type,
            visual_description=spec.visual_description,
            visual_payload_json=spec.visual_payload,
            layout_type=spec.layout_type,
            avatar_expression=spec.avatar_expression,
            avatar_gesture=spec.avatar_gesture,
            duration_estimate_sec=spec.duration_estimate_sec,
            source_refs_json=spec.source_refs,
            status="script_ready",
        )
        session.add(row)
        rows.append(row)
    await session.flush()
    return rows


async def build_and_persist_lesson_script(
    session: AsyncSession,
    lesson: TeachingLesson,
) -> tuple[TeachingScript, list[LessonSegment]]:
    """Build (or rebuild) structured ``LessonSegment`` rows from a Phase 2 ``TeachingLesson``."""
    script = build_script_from_lesson(
        lesson_json=lesson.lesson_json,
        language=lesson.language,
        sources_json=lesson.sources_json,
        max_part_seconds=settings.VIDEO_MAX_SEGMENT_SECONDS,
    )
    rows = await persist_teaching_script_segments(session, lesson, script)
    return script, rows


class MediaJobRunner:
    def __init__(
        self,
        session: AsyncSession,
        tts_provider: MithiLocalTTSProvider | None = None,
        storage: StorageService | None = None,
    ) -> None:
        self.session = session
        self.storage = storage or get_storage_service()
        self.tts_service = TTSService(
            session=session, provider=tts_provider, storage=self.storage
        )
        self.events = LearningEventRepository(session)

    async def create_or_get_job(
        self,
        *,
        user_id: UUID,
        lesson: TeachingLesson,
        voice_id: str,
        avatar_id: str,
        language: str,
    ) -> tuple[MediaGenerationJob, bool]:
        """Prevent duplicate active jobs while auto-recovering stale stuck jobs."""
        await ensure_default_avatars(self.session)
        chosen_avatar = select_teacher_for_lesson(
            subject=getattr(lesson, "subject", None),
            topic=lesson.topic,
            preferred_avatar_id=avatar_id,
        )
        req_key = compute_job_request_key(lesson.id, voice_id, chosen_avatar.id, language)
        existing = (
            await self.session.execute(
                select(MediaGenerationJob)
                .where(
                    MediaGenerationJob.user_id == user_id,
                    MediaGenerationJob.request_key == req_key,
                    MediaGenerationJob.status.in_(list(ACTIVE_JOB_STATUSES)),
                )
                .order_by(MediaGenerationJob.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing is not None:
            if _is_job_stale(existing):
                logger.warning("stale_media_job_recovered", job_id=str(existing.id), status=existing.status)
                existing.status = "failed"
                existing.current_stage = "Video generation timed out"
                existing.error_code = "STALE_JOB_TIMEOUT"
                existing.error_message = "The previous video request took too long and was stopped. Please try again."
                await self.session.flush()
            else:
                return existing, True

        job = MediaGenerationJob(
            user_id=user_id,
            lesson_id=lesson.id,
            request_key=req_key,
            status="queued",
            progress_pct=0,
            current_stage="Preparing your lesson",
            voice_id=voice_id,
            avatar_id=chosen_avatar.id,
            language=language,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.refresh(job)
        return job, False

    async def run_job(
        self,
        job_id: UUID,
        *,
        only_failed_segments: bool = False,
    ) -> MediaGenerationJob:
        started_at = time.monotonic()
        job = (
            await self.session.execute(
                select(MediaGenerationJob).where(MediaGenerationJob.id == job_id)
            )
        ).scalar_one()
        lesson = (
            await self.session.execute(
                select(TeachingLesson).where(TeachingLesson.id == job.lesson_id)
            )
        ).scalar_one()

        temp_dir = (
            Path(settings.LOCAL_STORAGE_ROOT)
            / "processing"
            / "temporary_files"
            / f"job_{job.id}"
        )

        try:
            # 1. Planning & Script Generation
            if await self._is_cancelled(job):
                return job
            job.status = "planning"
            job.current_stage = "Understanding the topic"
            job.progress_pct = 8
            job.error_message = None
            job.error_code = None
            await self.session.flush()

            segments = list(
                (
                    await self.session.execute(
                        select(LessonSegment)
                        .where(LessonSegment.lesson_id == lesson.id)
                        .order_by(LessonSegment.order_idx)
                    )
                )
                .scalars()
                .all()
            )
            if not segments:
                job.status = "script_generation"
                job.current_stage = "Creating your teacher's explanation"
                job.progress_pct = 15
                await self.session.flush()
                _, segments = await build_and_persist_lesson_script(self.session, lesson)

            job.total_segments = len(segments)
            await self.session.flush()

            # 2. Segment-wise local TTS audio generation (with cache)
            job.status = "audio_generation"
            job.current_stage = "Preparing voice narration"
            job.progress_pct = 25
            await self.session.flush()

            failed_ids: list[str] = []
            audio_by_seg_id: dict[UUID, tuple[AudioAsset, bytes]] = {}
            failed_set = set(job.failed_segment_ids_json or [])

            for idx, seg in enumerate(segments):
                if await self._is_cancelled(job):
                    return job
                job.current_segment_idx = idx
                job.current_stage = "Preparing voice narration"
                job.progress_pct = 25 + int((idx / max(1, len(segments))) * 35)
                await self.session.flush()

                # Reuse existing audio when retrying failed segments only
                if (
                    only_failed_segments
                    and str(seg.id) not in failed_set
                    and seg.audio_asset_id is not None
                ):
                    existing_audio = (
                        await self.session.execute(
                            select(AudioAsset).where(AudioAsset.id == seg.audio_asset_id)
                        )
                    ).scalar_one_or_none()
                    if existing_audio and await self.storage.file_exists(
                        existing_audio.storage_key
                    ):
                        stream = await self.storage.get_file(existing_audio.storage_key)
                        if stream is not None:
                            try:
                                audio_by_seg_id[seg.id] = (existing_audio, stream.read())
                                continue
                            finally:
                                stream.close()

                try:
                    audio_asset = await self.tts_service.synthesize_segment(
                        user_id=job.user_id,
                        text=seg.narration_text,
                        language=job.language,
                        voice_id=job.voice_id,
                        lesson_id=lesson.id,
                    )
                    seg.audio_asset_id = audio_asset.id
                    seg.status = "audio_ready"
                    seg.error_message = None
                    stream = await self.storage.get_file(audio_asset.storage_key)
                    if stream is None:
                        raise RuntimeError("Generated audio file missing from D: storage.")
                    try:
                        wav_bytes = stream.read()
                    finally:
                        stream.close()
                    audio_by_seg_id[seg.id] = (audio_asset, wav_bytes)
                except ProviderNotConfiguredError as exc:
                    seg.status = "failed"
                    seg.error_message = str(exc)
                    job.status = "failed"
                    job.current_stage = "Local voice model not available"
                    job.error_message = str(exc)
                    job.error_code = type(exc).__name__.upper()
                    job.failed_segment_ids_json = [str(seg.id)]
                    await self.session.flush()
                    return job
                except (ProviderError, ValueError, RuntimeError) as exc:
                    seg.status = "failed"
                    seg.error_message = str(exc)
                    failed_ids.append(str(seg.id))

            if failed_ids:
                job.status = "failed"
                job.current_stage = f"{len(failed_ids)} segment(s) failed"
                job.failed_segment_ids_json = failed_ids
                job.error_message = "One or more audio segments failed. Use retry-failed to recover."
                job.error_code = "SEGMENT_AUDIO_FAILED"
                await self.session.flush()
                return job

            # 3. Sync checkpoint timestamps with EXACT measured audio durations
            #    and pre-render educational diagram PNGs
            if await self._is_cancelled(job):
                return job
            job.status = "avatar_rendering"
            job.current_stage = "Creating lesson visuals"
            job.progress_pct = 65
            await self.session.flush()

            from app.db.models.phase4 import LearningCheckpoint

            seg_end_timestamps: dict[UUID, float] = {}
            part_elapsed: dict[int, float] = defaultdict(float)
            pause_sec = 0.18
            for idx, seg in enumerate(segments):
                audio_asset, _ = audio_by_seg_id[seg.id]
                seg_end = part_elapsed[seg.part_number] + float(audio_asset.duration_sec or 0.0)
                seg_end_timestamps[seg.id] = max(2.0, round(seg_end - 0.5, 1))
                next_same_part = (
                    idx + 1 < len(segments) and segments[idx + 1].part_number == seg.part_number
                )
                part_elapsed[seg.part_number] = seg_end + (pause_sec if next_same_part else 0.0)

            existing_cps = (
                await self.session.execute(
                    select(LearningCheckpoint).where(
                        LearningCheckpoint.lesson_id == lesson.id,
                        LearningCheckpoint.user_id == job.user_id,
                    )
                )
            ).scalars().all()
            for cp in existing_cps:
                if cp.segment_id is not None and cp.segment_id in seg_end_timestamps:
                    cp.timestamp_sec = seg_end_timestamps[cp.segment_id]
            await self.session.flush()

            parts_map: dict[int, list[RenderSegmentInput]] = defaultdict(list)
            for seg in segments:
                audio_asset, wav_bytes = audio_by_seg_id[seg.id]
                # Save standalone diagram artifact to D:\EduMentorAI\generated\diagrams\
                diag_img = render_visual_panel(
                    width=900,
                    height=620,
                    visual_type=seg.visual_type,
                    title=seg.title,
                    payload=seg.visual_payload_json,
                    subject_tag=lesson.topic[:28],
                    language=job.language,
                )
                dbuf = io.BytesIO()
                diag_img.save(dbuf, format="PNG")
                _, diag_key = build_generated_key("diagrams", job.user_id, ".png")
                await self.storage.upload_file(diag_key, io.BytesIO(dbuf.getvalue()), "image/png")
                seg.diagram_storage_key = diag_key
                seg.status = "ready"

                parts_map[seg.part_number].append(
                    RenderSegmentInput(
                        title=seg.title,
                        caption_text=seg.caption_text,
                        visual_type=seg.visual_type,
                        visual_payload=seg.visual_payload_json,
                        layout_type=seg.layout_type,
                        avatar_expression=seg.avatar_expression,
                        avatar_gesture=seg.avatar_gesture,
                        wav_bytes=wav_bytes,
                        duration_sec=audio_asset.duration_sec,
                        viseme_timeline=list(audio_asset.viseme_timeline_json or []),
                        subject_tag=lesson.topic[:28],
                        language=job.language,
                    )
                )

            # 4. FFmpeg 16:9 video composition per <= 10-minute part
            if await self._is_cancelled(job):
                return job
            job.status = "video_composition"
            job.current_stage = "Bringing everything together"
            job.progress_pct = 80
            await self.session.flush()

            # Replace prior videos for this lesson only on complete regeneration
            await self.session.execute(
                delete(VideoAsset).where(VideoAsset.lesson_id == lesson.id)
            )
            await self.session.flush()

            sorted_parts = sorted(parts_map.keys())
            total_parts = len(sorted_parts)
            video_ids: list[str] = []
            total_video_sec = 0.0

            for p_idx, part_num in enumerate(sorted_parts, start=1):
                part_temp = temp_dir / f"part_{part_num}"
                composed = compose_video_part(
                    parts_map[part_num],
                    avatar_id=job.avatar_id,
                    width=settings.VIDEO_WIDTH,
                    height=settings.VIDEO_HEIGHT,
                    fps=settings.VIDEO_FPS,
                    temp_dir=part_temp,
                )

                _, video_key = build_generated_key("videos", job.user_id, ".mp4")
                _, vtt_key = build_generated_key("videos", job.user_id, ".vtt")
                _, thumb_key = build_generated_key("images", job.user_id, ".png")

                await self.storage.upload_file(
                    video_key, io.BytesIO(composed.mp4_bytes), "video/mp4"
                )
                await self.storage.upload_file(
                    vtt_key, io.BytesIO(composed.vtt_content.encode("utf-8")), "text/vtt"
                )
                await self.storage.upload_file(
                    thumb_key, io.BytesIO(composed.thumbnail_png), "image/png"
                )

                first_audio = audio_by_seg_id[segments[0].id][0]
                v_asset = VideoAsset(
                    user_id=job.user_id,
                    lesson_id=lesson.id,
                    part_number=part_num,
                    total_parts=total_parts,
                    video_storage_key=video_key,
                    caption_storage_key=vtt_key,
                    thumbnail_storage_key=thumb_key,
                    mime_type="video/mp4",
                    width=composed.width,
                    height=composed.height,
                    fps=composed.fps,
                    duration_sec=composed.duration_sec,
                    file_size=len(composed.mp4_bytes),
                    avatar_id=job.avatar_id,
                    language=job.language,
                    voice_id=job.voice_id,
                    lipsync_method=first_audio.lipsync_method,
                    status="ready",
                )
                self.session.add(v_asset)
                await self.session.flush()
                video_ids.append(str(v_asset.id))
                total_video_sec += composed.duration_sec
                job.progress_pct = 80 + int((p_idx / max(1, total_parts)) * 18)
                await self.session.flush()

            elapsed = round(time.monotonic() - started_at, 2)
            job.status = "completed"
            job.current_stage = "Your video lesson is ready!"
            job.progress_pct = 100
            job.failed_segment_ids_json = []
            job.output_video_ids_json = video_ids
            job.metrics_json = {
                "render_wall_sec": elapsed,
                "total_video_duration_sec": round(total_video_sec, 2),
                "total_parts": total_parts,
                "avatar_engine": "animated_human_2d_cpu",
                "vram_used_mb": 0,
            }
            await self.session.flush()

            await self.events.record(
                job.user_id,
                "video_generated",
                {
                    "job_id": str(job.id),
                    "lesson_id": str(lesson.id),
                    "parts": total_parts,
                    "duration_sec": round(total_video_sec, 2),
                },
            )
            return job
        except Exception as exc:
            logger.error("media_job_failed", job_id=str(job.id), error=str(exc))
            job.status = "failed"
            job.current_stage = "Failed"
            job.error_message = str(exc)[:500]
            job.error_code = type(exc).__name__.upper()
            await self.session.flush()
            return job
        finally:
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    async def _is_cancelled(self, job: MediaGenerationJob) -> bool:
        await self.session.refresh(job)
        if job.cancel_requested:
            job.status = "cancelled"
            job.current_stage = "Cancelled"
            await self.session.flush()
            return True
        return False
