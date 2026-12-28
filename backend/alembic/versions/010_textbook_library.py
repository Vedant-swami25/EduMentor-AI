"""Additive migration 010: centralized textbook library tables."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "010_textbook_library"
down_revision = "009_phase5_intel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "textbook_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("board_code", sa.String(32), nullable=False),
        sa.Column("state_code", sa.String(16), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("official_url", sa.String(500), nullable=False),
        sa.Column("catalog_url", sa.String(500), nullable=True),
        sa.Column("integration_status", sa.String(32), nullable=False, server_default="registry_only"),
        sa.Column("copyright_summary", sa.Text(), nullable=False),
        sa.Column("redistribution_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("embedding_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("automated_sync_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(32), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_textbook_sources_code", "textbook_sources", ["code"])
    op.create_index("ix_textbook_sources_board_state", "textbook_sources", ["board_code", "state_code"])
    op.create_index("ix_textbook_sources_status", "textbook_sources", ["integration_status"])

    op.create_table(
        "textbooks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("source_code", sa.String(64), sa.ForeignKey("textbook_sources.code", ondelete="CASCADE"), nullable=False),
        sa.Column("external_key", sa.String(160), nullable=False),
        sa.Column("board_code", sa.String(32), nullable=False),
        sa.Column("state_code", sa.String(16), nullable=True),
        sa.Column("class_level", sa.Integer(), nullable=False),
        sa.Column("subject_code", sa.String(64), nullable=True),
        sa.Column("subject_name", sa.String(120), nullable=False),
        sa.Column("medium", sa.String(64), nullable=False, server_default="English"),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("edition", sa.String(100), nullable=True),
        sa.Column("syllabus_year", sa.String(32), nullable=True),
        sa.Column("publisher", sa.String(200), nullable=True),
        sa.Column("cover_image_url", sa.String(500), nullable=True),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("official_source_url", sa.String(500), nullable=False),
        sa.Column("document_url", sa.String(500), nullable=True),
        sa.Column("access_type", sa.String(40), nullable=False, server_default="official_external_link"),
        sa.Column("copyright_status", sa.String(200), nullable=False),
        sa.Column("redistribution_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("embedding_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("download_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("chapter_count", sa.Integer(), nullable=True),
        sa.Column("availability_status", sa.String(32), nullable=False, server_default="link_verified"),
        sa.Column("metadata_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_code", "external_key", name="uq_textbook_source_ext_key"),
    )
    op.create_index("ix_textbooks_board_class", "textbooks", ["board_code", "class_level"])
    op.create_index("ix_textbooks_state_class", "textbooks", ["state_code", "class_level"])
    op.create_index("ix_textbooks_subject_medium", "textbooks", ["subject_name", "medium"])
    op.create_index("ix_textbooks_availability", "textbooks", ["availability_status"])

    op.create_table(
        "textbook_chapters",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("textbook_id", sa.Uuid(as_uuid=True), sa.ForeignKey("textbooks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("topics_json", json_type, nullable=False),
        sa.Column("official_chapter_url", sa.String(500), nullable=True),
        sa.Column("start_page", sa.Integer(), nullable=True),
        sa.Column("is_sample", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("textbook_id", "chapter_number", name="uq_textbook_chapter_num"),
    )
    op.create_index("ix_textbook_chapters_book_id", "textbook_chapters", ["textbook_id"])

    op.create_table(
        "textbook_sync_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("source_code", sa.String(64), sa.ForeignKey("textbook_sources.code", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("items_checked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items_added", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items_marked_unavailable", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_textbook_sync_logs_source", "textbook_sync_logs", ["source_code"])
    op.create_index("ix_textbook_sync_logs_started", "textbook_sync_logs", ["started_at"])


def downgrade() -> None:
    op.drop_table("textbook_sync_logs")
    op.drop_table("textbook_chapters")
    op.drop_table("textbooks")
    op.drop_table("textbook_sources")
