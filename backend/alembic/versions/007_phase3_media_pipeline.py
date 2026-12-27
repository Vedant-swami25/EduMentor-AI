"""Phase 3 additive migration: lesson_segments, audio_assets, video_assets,
avatar_configurations, media_generation_jobs, and tts_usage_records.

Never drops or mutates existing Phase 1 / Phase 2 tables or data.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "007_phase3_media_pipeline"
down_revision = "006_phase2_teaching_rag"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "avatar_configurations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("engine_type", sa.String(length=32), nullable=False, server_default="2d_vector"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("recommended_voice_id", sa.String(length=64), nullable=False, server_default="Kore"),
        sa.Column("style_json", json_type, nullable=False),
        sa.Column("asset_storage_key", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audio_assets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("teaching_lessons.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("voice_id", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=20), nullable=False, server_default="en"),
        sa.Column("mime_type", sa.String(length=80), nullable=False, server_default="audio/wav"),
        sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_sec", sa.Float(), nullable=False, server_default="0"),
        sa.Column("sample_rate", sa.Integer(), nullable=False, server_default="24000"),
        sa.Column("is_cached", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "lipsync_method",
            sa.String(length=40),
            nullable=False,
            server_default="grapheme_vad_viseme",
        ),
        sa.Column("viseme_timeline_json", json_type, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ready"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audio_assets_user_id", "audio_assets", ["user_id"])
    op.create_index("ix_audio_assets_cache_key", "audio_assets", ["cache_key"])
    op.create_index("ix_audio_assets_lesson_id", "audio_assets", ["lesson_id"])

    op.create_table(
        "lesson_segments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "lesson_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("order_idx", sa.Integer(), nullable=False),
        sa.Column("part_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("narration_text", sa.Text(), nullable=False),
        sa.Column("caption_text", sa.Text(), nullable=False),
        sa.Column("visual_type", sa.String(length=40), nullable=False, server_default="bullet_board"),
        sa.Column("visual_description", sa.Text(), nullable=False, server_default=""),
        sa.Column("visual_payload_json", json_type, nullable=False),
        sa.Column(
            "layout_type",
            sa.String(length=40),
            nullable=False,
            server_default="teacher_and_diagram",
        ),
        sa.Column(
            "avatar_expression", sa.String(length=32), nullable=False, server_default="explaining"
        ),
        sa.Column(
            "avatar_gesture", sa.String(length=32), nullable=False, server_default="explaining"
        ),
        sa.Column("duration_estimate_sec", sa.Float(), nullable=False, server_default="15"),
        sa.Column("source_refs_json", json_type, nullable=False),
        sa.Column(
            "audio_asset_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("audio_assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("diagram_storage_key", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="script_ready"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("lesson_id", "order_idx", name="uq_lesson_segment_order"),
    )
    op.create_index("ix_lesson_segments_lesson_id", "lesson_segments", ["lesson_id"])
    op.create_index("ix_lesson_segments_user_id", "lesson_segments", ["user_id"])

    op.create_table(
        "video_assets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("part_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("total_parts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("video_storage_key", sa.String(length=500), nullable=False),
        sa.Column("caption_storage_key", sa.String(length=500), nullable=True),
        sa.Column("thumbnail_storage_key", sa.String(length=500), nullable=True),
        sa.Column("mime_type", sa.String(length=80), nullable=False, server_default="video/mp4"),
        sa.Column("width", sa.Integer(), nullable=False, server_default="1280"),
        sa.Column("height", sa.Integer(), nullable=False, server_default="720"),
        sa.Column("fps", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("duration_sec", sa.Float(), nullable=False, server_default="0"),
        sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avatar_id", sa.String(length=64), nullable=False, server_default="ananya_2d"),
        sa.Column("language", sa.String(length=20), nullable=False, server_default="en"),
        sa.Column("voice_id", sa.String(length=64), nullable=False, server_default="Kore"),
        sa.Column(
            "lipsync_method",
            sa.String(length=40),
            nullable=False,
            server_default="grapheme_vad_viseme",
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ready"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_video_assets_user_id", "video_assets", ["user_id"])
    op.create_index("ix_video_assets_lesson_id", "video_assets", ["lesson_id"])

    op.create_table(
        "media_generation_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lesson_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("request_key", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("progress_pct", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_stage", sa.String(length=64), nullable=False, server_default="Queued"),
        sa.Column("current_segment_idx", sa.Integer(), nullable=True),
        sa.Column("total_segments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("voice_id", sa.String(length=64), nullable=False, server_default="Kore"),
        sa.Column("avatar_id", sa.String(length=64), nullable=False, server_default="ananya_2d"),
        sa.Column("language", sa.String(length=20), nullable=False, server_default="en"),
        sa.Column("failed_segment_ids_json", json_type, nullable=False),
        sa.Column("output_video_ids_json", json_type, nullable=False),
        sa.Column("metrics_json", json_type, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column(
            "cancel_requested", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_media_jobs_user_id", "media_generation_jobs", ["user_id"])
    op.create_index("ix_media_jobs_lesson_id", "media_generation_jobs", ["lesson_id"])
    op.create_index("ix_media_jobs_request_key", "media_generation_jobs", ["user_id", "request_key"])

    op.create_table(
        "tts_usage_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(length=40), nullable=False, server_default="gemini"),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("voice_id", sa.String(length=64), nullable=False, server_default="Kore"),
        sa.Column("language", sa.String(length=20), nullable=False, server_default="en"),
        sa.Column("input_chars", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("audio_duration_sec", sa.Float(), nullable=False, server_default="0"),
        sa.Column("cache_hit", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="success"),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tts_usage_model_created", "tts_usage_records", ["model", "created_at"])
    op.create_index("ix_tts_usage_user_id", "tts_usage_records", ["user_id"])


def downgrade() -> None:
    op.drop_table("tts_usage_records")
    op.drop_table("media_generation_jobs")
    op.drop_table("video_assets")
    op.drop_table("lesson_segments")
    op.drop_table("audio_assets")
    op.drop_table("avatar_configurations")
