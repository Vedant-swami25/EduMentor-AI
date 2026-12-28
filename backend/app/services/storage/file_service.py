"""Centralized file lifecycle service coordinating StorageService and DB metadata.

Handles:
- Validated uploads (extension, MIME, executable blocklist, size limit)
- Atomic physical writes via StorageService with automatic rollback if DB fails
- Owner-verified retrieval & streaming
- Owner-verified deletion (physical file + metadata update)
- Processing artifact storage and temporary-file cleanup
- Generated media storage under ``generated/<subdir>/``
"""
from __future__ import annotations

import io
from typing import BinaryIO
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.db.models.stored_file import StoredFile
from app.db.repositories.stored_files import StoredFileRepository
from app.services.storage.factory import get_storage_service
from app.services.storage.interface import StorageService
from app.services.storage.paths import (
    build_generated_key,
    build_processing_key,
    build_upload_storage_key,
    canonical_mime_for_extension,
    validate_upload_file,
)

logger = get_logger("file_service")


class FileNotFoundError_(Exception):
    """Raised when a file does not exist or does not belong to the requesting user."""


class FileValidationError(ValueError):
    """Raised when an uploaded file violates validation or size constraints."""


class FileService:
    """Business-logic coordinator over StorageService + StoredFileRepository."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageService | None = None,
    ) -> None:
        self.session = session
        self.repo = StoredFileRepository(session)
        self.storage = storage or get_storage_service()

    @property
    def max_upload_bytes(self) -> int:
        return settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    async def save_upload(
        self,
        user_id: UUID,
        filename: str,
        content_type: str | None,
        content: bytes,
    ) -> StoredFile:
        """Validate, save physically via StorageService, and persist metadata in DB.

        If DB persistence fails after writing the file, the physical file is deleted
        immediately to prevent orphaned files.
        """
        if not content:
            raise FileValidationError("Uploaded file is empty.")
        if len(content) > self.max_upload_bytes:
            raise FileValidationError(
                f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
            )

        try:
            sanitized_name, ext, rule = validate_upload_file(
                filename, content_type, content=content
            )
        except ValueError as exc:
            raise FileValidationError(str(exc)) from exc

        normalized_mime = canonical_mime_for_extension(ext, content_type)
        stored_filename, storage_key = build_upload_storage_key(rule, user_id, ext)

        # 1. Persist binary via StorageService (atomic on LocalStorageAdapter)
        await self.storage.upload_file(
            key=storage_key,
            file=io.BytesIO(content),
            content_type=normalized_mime,
            metadata={"owner_id": str(user_id), "category": rule.category},
        )

        # 2. Persist relative metadata in DB; clean up physical file if DB fails
        record = StoredFile(
            user_id=user_id,
            original_filename=sanitized_name,
            stored_filename=stored_filename,
            storage_key=storage_key,
            file_category=rule.category,
            mime_type=normalized_mime,
            file_size=len(content),
            storage_backend=settings.STORAGE_BACKEND.lower().strip(),
            processing_status="uploaded",
            availability_status="available",
        )
        try:
            return await self.repo.create(record)
        except Exception:
            logger.error(
                "file_metadata_persist_failed_rolling_back_storage",
                storage_key=storage_key,
                user_id=str(user_id),
            )
            await self.storage.delete_file(storage_key)
            raise

    async def list_files(
        self,
        user_id: UUID,
        category: str | None = None,
    ) -> list[StoredFile]:
        return await self.repo.list_by_user(user_id, category=category)

    async def get_metadata(self, user_id: UUID, file_id: UUID) -> StoredFile:
        record = await self.repo.get_by_id_for_user(file_id, user_id)
        if record is None or record.availability_status == "deleted":
            raise FileNotFoundError_("File not found.")
        return record

    async def retrieve_file(
        self, user_id: UUID, file_id: UUID
    ) -> tuple[StoredFile, BinaryIO]:
        record = await self.get_metadata(user_id, file_id)
        if record.availability_status != "available":
            raise FileNotFoundError_("File is not available.")

        stream = await self.storage.get_file(record.storage_key)
        if stream is None:
            await self.repo.update_status(record, availability_status="missing")
            raise FileNotFoundError_("Stored file could not be located.")
        return record, stream

    async def delete_file(self, user_id: UUID, file_id: UUID) -> StoredFile:
        record = await self.get_metadata(user_id, file_id)
        await self.storage.delete_file(record.storage_key)
        return await self.repo.mark_deleted(record)

    async def save_processing_artifact(
        self,
        file_id: UUID,
        subdir: str,
        filename: str,
        content: bytes,
        content_type: str = "text/plain",
    ) -> str:
        """Save extracted text, thumbnail, or intermediate file under ``processing/``."""
        key = build_processing_key(subdir, file_id, filename)
        await self.storage.upload_file(
            key=key,
            file=io.BytesIO(content),
            content_type=content_type,
        )
        return key

    async def save_generated_media(
        self,
        user_id: UUID,
        subdir: str,
        original_filename: str,
        ext: str,
        content: bytes,
        content_type: str,
    ) -> StoredFile:
        """Save AI-generated media under ``generated/<subdir>/`` and record metadata."""
        stored_filename, storage_key = build_generated_key(subdir, user_id, ext)
        await self.storage.upload_file(
            key=storage_key,
            file=io.BytesIO(content),
            content_type=content_type,
        )
        record = StoredFile(
            user_id=user_id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_key=storage_key,
            file_category=f"generated_{subdir}",
            mime_type=content_type,
            file_size=len(content),
            storage_backend=settings.STORAGE_BACKEND.lower().strip(),
            processing_status="completed",
            availability_status="available",
        )
        try:
            return await self.repo.create(record)
        except Exception:
            await self.storage.delete_file(storage_key)
            raise

    async def cleanup_processing_temp(self, file_id: UUID) -> int:
        """Clean temporary processing files for a specific document/file ID."""
        return await self.storage.cleanup_prefix(f"processing/temporary_files/{file_id}")
