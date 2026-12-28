"""Phase 3 SQLAlchemy models: Lesson Segments, Audio/Video Assets, Avatar Configs,
Media Generation Jobs, and legacy TTS Usage Ledger.

All binary media files live on ``D:\\EduMentorAI\\`` via ``StorageService``.
Database rows store **only relative POSIX storage keys** and metadata.
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.connection import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AvatarConfiguration(Base):
    """Lightweight self-hosted 2D avatar personas (no paid cloud avatars)."""

    __tablename__ = "avatar_configurations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    engine_type: Mapped[str] = mapped_column(String(32), default="2d_vector", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommended_voice_id: Mapped[str] = mapped_column(String(64), default="charvi", nullable=False)
    style_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    asset_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class AudioAsset(Base):
    """Cached or generated narration audio stored on D:\\EduMentorAI\\generated\\audio\\."""

    __tablename__ = "audio_assets"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    lesson_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    cache_key: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    voice_id: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    mime_type: Mapped[str] = mapped_column(String(80), default="audio/wav", nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sample_rate: Mapped[int] = mapped_column(Integer, default=24000, nullable=False)
    is_cached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    lipsync_method: Mapped[str] = mapped_column(
        String(40), default="grapheme_vad_viseme", nullable=False
    )
    viseme_timeline_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ready", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_audio_assets_user_id", "user_id"),
        Index("ix_audio_assets_cache_key", "cache_key"),
        Index("ix_audio_assets_lesson_id", "lesson_id"),
    )


class LessonSegment(Base):
    """Structured teaching segment linking narration, visuals, avatar cues & audio."""

    __tablename__ = "lesson_segments"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    lesson_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    order_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    part_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, nullable=False)
    caption_text: Mapped[str] = mapped_column(Text, nullable=False)
    visual_type: Mapped[str] = mapped_column(String(40), default="bullet_board", nullable=False)
    visual_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    visual_payload_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    layout_type: Mapped[str] = mapped_column(
        String(40), default="teacher_and_diagram", nullable=False
    )
    avatar_expression: Mapped[str] = mapped_column(String(32), default="explaining", nullable=False)
    avatar_gesture: Mapped[str] = mapped_column(String(32), default="explaining", nullable=False)
    duration_estimate_sec: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    source_refs_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    audio_asset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("audio_assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    diagram_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="script_ready", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("lesson_id", "order_idx", name="uq_lesson_segment_order"),
        Index("ix_lesson_segments_lesson_id", "lesson_id"),
        Index("ix_lesson_segments_user_id", "user_id"),
    )


class VideoAsset(Base):
    """Rendered 16:9 teaching video part (<= 600s each) on D:\\EduMentorAI\\generated\\videos\\."""

    __tablename__ = "video_assets"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    lesson_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
        nullable=False,
    )
    part_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    total_parts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    video_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    caption_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    thumbnail_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(80), default="video/mp4", nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=720, nullable=False)
    fps: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avatar_id: Mapped[str] = mapped_column(String(64), default="ananya_2d", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    voice_id: Mapped[str] = mapped_column(String(64), default="charvi", nullable=False)
    lipsync_method: Mapped[str] = mapped_column(
        String(40), default="grapheme_vad_viseme", nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="ready", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_video_assets_user_id", "user_id"),
        Index("ix_video_assets_lesson_id", "lesson_id"),
    )


class MediaGenerationJob(Base):
    """Persistent background job for script -> TTS -> avatar -> FFmpeg composition."""

    __tablename__ = "media_generation_jobs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    lesson_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
        nullable=False,
    )
    request_key: Mapped[str] = mapped_column(String(64), nullable=False)
    # queued | planning | script_generation | audio_generation |
    # avatar_rendering | video_composition | completed | failed | cancelled
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_stage: Mapped[str] = mapped_column(String(64), default="Queued", nullable=False)
    current_segment_idx: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_segments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    voice_id: Mapped[str] = mapped_column(String(64), default="charvi", nullable=False)
    avatar_id: Mapped[str] = mapped_column(String(64), default="ananya_2d", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    failed_segment_ids_json: Mapped[list] = mapped_column(
        JSONVariant, default=list, nullable=False
    )
    output_video_ids_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_media_jobs_user_id", "user_id"),
        Index("ix_media_jobs_lesson_id", "lesson_id"),
        Index("ix_media_jobs_request_key", "user_id", "request_key"),
    )


class TTSUsageRecord(Base):
    """Per-model Gemini TTS usage & strict free-tier quota guard ledger."""

    __tablename__ = "tts_usage_records"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(40), default="local", nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    voice_id: Mapped[str] = mapped_column(String(64), default="charvi", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    input_chars: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    audio_duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="success", nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_tts_usage_model_created", "model", "created_at"),
        Index("ix_tts_usage_user_id", "user_id"),
    )
