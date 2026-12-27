from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.connection import Base

if TYPE_CHECKING:
    from app.db.models.user import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StoredFile(Base):
    """Database metadata for user-uploaded and AI-generated files.

    Stores ONLY metadata and a provider-agnostic relative ``storage_key``
    (e.g. ``uploads/documents/pdf/<user_id>/<uuid>.pdf``). Binary contents and
    absolute drive paths such as ``D:\\`` are never stored in this table.
    """

    __tablename__ = "stored_files"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    file_category: Mapped[str] = mapped_column(String(100), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(30), default="local", nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(30), default="uploaded", nullable=False
    )
    availability_status: Mapped[str] = mapped_column(
        String(30), default="available", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    owner: Mapped["User"] = relationship("User")

    __table_args__ = (
        Index("ix_stored_files_user_id", "user_id"),
        Index("ix_stored_files_user_status", "user_id", "availability_status"),
        Index("ix_stored_files_category", "file_category"),
        Index("ix_stored_files_storage_key", "storage_key", unique=True),
    )
