"""Centralized Textbook Library SQLAlchemy models.

Stores official source registries, verified textbook metadata, chapter listings,
and controlled synchronization audit logs.

Copyright & Access Guarantees:
- Never stores unauthorized copyrighted PDFs or binary blobs.
- Tracks ``redistribution_allowed``, ``embedding_allowed``, and ``download_allowed``
  explicitly; defaults are restrictive (``False``).
- Uses ``Uuid(as_uuid=True)`` and ``JSONVariant`` (JSONB on Postgres, JSON on SQLite)
  so unit/integration tests run cleanly alongside live Neon PostgreSQL.
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.connection import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TextbookSource(Base):
    """Extensible registry of official government/board textbook portals."""

    __tablename__ = "textbook_sources"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    board_code: Mapped[str] = mapped_column(String(32), nullable=False)
    # CBSE | ICSE | STATE_BOARD
    state_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    official_url: Mapped[str] = mapped_column(String(500), nullable=False)
    catalog_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    integration_status: Mapped[str] = mapped_column(
        String(32), default="registry_only", nullable=False
    )
    # verified | registry_only | unavailable
    copyright_summary: Mapped[str] = mapped_column(Text, nullable=False)
    redistribution_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    embedding_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    automated_sync_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    textbooks: Mapped[list["Textbook"]] = relationship(
        "Textbook", back_populates="source", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_textbook_sources_board_state", "board_code", "state_code"),
        Index("ix_textbook_sources_status", "integration_status"),
    )


class Textbook(Base):
    """Centralized, copyright-aware textbook metadata entry."""

    __tablename__ = "textbooks"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("textbook_sources.code", ondelete="CASCADE"), nullable=False
    )
    external_key: Mapped[str] = mapped_column(String(160), nullable=False)
    board_code: Mapped[str] = mapped_column(String(32), nullable=False)
    state_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    class_level: Mapped[int] = mapped_column(Integer, nullable=False)
    subject_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subject_name: Mapped[str] = mapped_column(String(120), nullable=False)
    medium: Mapped[str] = mapped_column(String(64), default="English", nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    edition: Mapped[str | None] = mapped_column(String(100), nullable=True)
    syllabus_year: Mapped[str | None] = mapped_column(String(32), nullable=True)
    publisher: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    official_source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    document_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    access_type: Mapped[str] = mapped_column(
        String(40), default="official_external_link", nullable=False
    )
    # official_external_link | authorized_pdf | authorized_embedded_reader
    # | publisher_purchase_link | metadata_only
    copyright_status: Mapped[str] = mapped_column(String(200), nullable=False)
    redistribution_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    embedding_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    download_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    chapter_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    availability_status: Mapped[str] = mapped_column(
        String(32), default="link_verified", nullable=False
    )
    # available | link_verified | unverified | unavailable
    metadata_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    source: Mapped["TextbookSource"] = relationship("TextbookSource", back_populates="textbooks")
    chapters: Mapped[list["TextbookChapter"]] = relationship(
        "TextbookChapter", back_populates="textbook", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("source_code", "external_key", name="uq_textbook_source_ext_key"),
        Index("ix_textbooks_board_class", "board_code", "class_level"),
        Index("ix_textbooks_state_class", "state_code", "class_level"),
        Index("ix_textbooks_subject_medium", "subject_name", "medium"),
        Index("ix_textbooks_availability", "availability_status"),
    )


class TextbookChapter(Base):
    """Chapter metadata linked to a textbook (zero fabricated chapter text)."""

    __tablename__ = "textbook_chapters"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    textbook_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("textbooks.id", ondelete="CASCADE"), nullable=False
    )
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    topics_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    official_chapter_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    start_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    textbook: Mapped["Textbook"] = relationship("Textbook", back_populates="chapters")

    __table_args__ = (
        UniqueConstraint("textbook_id", "chapter_number", name="uq_textbook_chapter_num"),
        Index("ix_textbook_chapters_book_id", "textbook_id"),
    )


class TextbookSyncLog(Base):
    """Controlled metadata sync audit log (never deletes records silently)."""

    __tablename__ = "textbook_sync_logs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("textbook_sources.code", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    # success | partial | skipped_policy | failed
    items_checked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_added: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_marked_unavailable: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_textbook_sync_logs_source", "source_code"),
        Index("ix_textbook_sync_logs_started", "started_at"),
    )
