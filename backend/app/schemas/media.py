from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LessonSegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    order_idx: int
    part_number: int
    title: str
    narration_text: str
    caption_text: str
    visual_type: str
    visual_description: str
    visual_payload_json: dict[str, Any] = Field(default_factory=dict)
    layout_type: str
    avatar_expression: str
    avatar_gesture: str
    duration_estimate_sec: float
    source_refs_json: list[dict[str, Any]] = Field(default_factory=list)
    audio_asset_id: UUID | None = None
    status: str
    error_message: str | None = None


class AudioAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID | None = None
    provider: str
    model: str
    voice_id: str
    language: str
    mime_type: str
    file_size: int
    duration_sec: float
    sample_rate: int
    is_cached: bool
    lipsync_method: str
    status: str
    created_at: datetime


class VideoAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    part_number: int
    total_parts: int
    mime_type: str
    width: int
    height: int
    fps: int
    duration_sec: float
    file_size: int
    avatar_id: str
    language: str
    voice_id: str
    lipsync_method: str
    status: str
    has_captions: bool = False
    has_thumbnail: bool = False
    created_at: datetime


class AvatarConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    display_name: str
    engine_type: str
    description: str
    recommended_voice_id: str
    style_json: dict[str, Any] = Field(default_factory=dict)
    is_active: bool


class CreateVideoJobRequest(BaseModel):
    lesson_id: UUID
    voice_id: str | None = Field(default=None, max_length=64)
    avatar_id: str = Field(default="ananya_2d", max_length=64)
    language: str | None = Field(default=None, max_length=20)


class AutoGenerateVideoRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=200)
    class_level: int | None = Field(default=None, ge=1, le=12)
    board: str | None = Field(default=None, max_length=40)
    subject: str | None = Field(default=None, max_length=80)
    language: str | None = Field(default=None, max_length=20)
    voice_id: str | None = Field(default=None, max_length=64)
    avatar_id: str = Field(default="ananya_2d", max_length=64)


class AutoGenerateVideoResponse(BaseModel):
    lesson_id: UUID
    topic: str
    lesson_title: str
    language: str
    complexity: str
    is_broad_topic: bool = False
    broad_topic_note: str | None = None
    suggested_subtopics: list[str] = Field(default_factory=list)
    estimated_duration_sec: float
    segment_count: int
    job: "MediaJobResponse"


class MediaJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    status: str
    progress_pct: int
    current_stage: str
    current_segment_idx: int | None = None
    total_segments: int
    voice_id: str
    avatar_id: str
    language: str
    failed_segment_ids_json: list[str] = Field(default_factory=list)
    output_video_ids_json: list[str] = Field(default_factory=list)
    metrics_json: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    error_code: str | None = None
    cancel_requested: bool
    is_duplicate: bool = False
    estimated_total_sec: int | None = None
    estimated_remaining_sec: int | None = None
    estimate_source: str | None = None
    created_at: datetime
    updated_at: datetime


class TTSPreviewRequest(BaseModel):
    text: str = Field(
        default="Hello! Welcome to EduMentorAI. Let's learn together step by step.",
        min_length=2,
        max_length=300,
    )
    voice_id: str | None = Field(default=None, max_length=64)
    language: str = Field(default="en", max_length=20)
