"""Phase 2 SQLAlchemy models for Document Intelligence, RAG (1024-dim pgvector),
Personalized Lessons, and AI Usage/Cost Tracking.

Portable design:
- Uses ``Uuid(as_uuid=True)`` and ``JSONVariant`` (JSONB on PostgreSQL, JSON on SQLite).
- Uses ``pgvector.sqlalchemy.Vector(1024)`` on PostgreSQL and ``JSON`` float list on SQLite
  so unit/integration tests run real SQL queries without needing Postgres.
- References ``stored_files`` for physical files on ``D:\\EduMentorAI`` (zero binary blobs
  and zero absolute Windows paths stored in the database).
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import DEFAULT_JINA_EMBEDDING_DIM
from app.db.connection import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")
EmbeddingVariant = JSON(none_as_null=True).with_variant(
    Vector(DEFAULT_JINA_EMBEDDING_DIM), "postgresql"
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TeachingDocument(Base):
    """Student document enrolled into the Phase 2 intelligence & RAG pipeline."""

    __tablename__ = "teaching_documents"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    stored_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stored_files.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="uploaded", nullable=False)
    # Status values: uploaded, queued, processing, ocr_required, embedding, ready, failed
    ocr_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_artifact_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    structure_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    pages: Mapped[list["TeachingDocumentPage"]] = relationship(
        "TeachingDocumentPage", back_populates="document", cascade="all, delete-orphan"
    )
    sections: Mapped[list["TeachingDocumentSection"]] = relationship(
        "TeachingDocumentSection", back_populates="document", cascade="all, delete-orphan"
    )
    chunks: Mapped[list["TeachingDocumentChunk"]] = relationship(
        "TeachingDocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_teaching_documents_user_id", "user_id"),
        Index("ix_teaching_documents_user_status", "user_id", "status"),
        Index("ix_teaching_documents_content_hash", "user_id", "content_hash"),
    )


class TeachingDocumentPage(Base):
    """Normalized extracted page metadata and text for a document."""

    __tablename__ = "teaching_document_pages"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(40), default="local", nullable=False)
    needs_ocr: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tables_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    figure_refs_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    document: Mapped["TeachingDocument"] = relationship(
        "TeachingDocument", back_populates="pages"
    )

    __table_args__ = (
        UniqueConstraint("document_id", "page_number", name="uq_teaching_doc_page"),
        Index("ix_teaching_doc_pages_doc_id", "document_id"),
    )


class TeachingDocumentSection(Base):
    """Detected chapter / section / topic / subtopic / definition / formula / exercise."""

    __tablename__ = "teaching_document_sections"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    parent_section_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_document_sections.id", ondelete="CASCADE"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    section_type: Mapped[str] = mapped_column(String(40), default="section", nullable=False)
    start_page: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    end_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    order_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    document: Mapped["TeachingDocument"] = relationship(
        "TeachingDocument", back_populates="sections"
    )

    __table_args__ = (Index("ix_teaching_doc_sections_doc_id", "document_id"),)


class TeachingDocumentChunk(Base):
    """Semantic/structural document chunk with 1024-dim jina-embeddings-v5-text-small vector."""

    __tablename__ = "teaching_document_chunks"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    section_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_document_sections.id", ondelete="SET NULL"),
        nullable=True,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingVariant, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    document: Mapped["TeachingDocument"] = relationship(
        "TeachingDocument", back_populates="chunks"
    )

    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_teaching_chunk_doc_idx"),
        UniqueConstraint("document_id", "content_hash", name="uq_teaching_chunk_doc_hash"),
        Index("ix_teaching_chunks_user_id", "user_id"),
        Index("ix_teaching_chunks_doc_id", "document_id"),
    )


class TeachingLesson(Base):
    """Persisted structured lesson generated by Nemotron 3 Ultra."""

    __tablename__ = "teaching_lessons"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    topic: Mapped[str] = mapped_column(String(300), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    # basic_overview | for_exam | topic_mastery
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    # en | hi | hinglish
    answer_source: Mapped[str] = mapped_column(
        String(32), default="general_knowledge", nullable=False
    )
    exam_details: Mapped[str | None] = mapped_column(String(300), nullable=True)
    lesson_json: Mapped[dict] = mapped_column(JSONVariant, nullable=False)
    sources_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    providers_used_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    grounded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_teaching_lessons_user_id", "user_id"),
        Index("ix_teaching_lessons_created_at", "created_at"),
    )


class LessonMessage(Base):
    """Persistent conversational follow-up history attached to a TeachingLesson."""

    __tablename__ = "lesson_messages"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    lesson_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # student | teacher
    intent: Mapped[str] = mapped_column(String(40), default="doubt", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    grounded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_lesson_messages_lesson_id", "lesson_id"),
        Index("ix_lesson_messages_user_id", "user_id"),
        Index("ix_lesson_messages_created_at", "created_at"),
    )


class AIUsageLog(Base):
    """Provider usage & estimated cost ledger for budget enforcement."""

    __tablename__ = "ai_usage_logs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ocr_pages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    request_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="success", nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_ai_usage_logs_created_at", "created_at"),
        Index("ix_ai_usage_logs_provider_created", "provider", "created_at"),
        Index("ix_ai_usage_logs_user_id", "user_id"),
    )
