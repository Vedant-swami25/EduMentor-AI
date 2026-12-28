from collections.abc import Iterator
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.logging import get_logger
from app.db.connection import get_db
from app.db.models.user import User
from app.schemas.files import StoredFileListResponse, StoredFileResponse
from app.services.storage.factory import get_storage_status
from app.services.storage.file_service import (
    FileNotFoundError_,
    FileService,
    FileValidationError,
)

router = APIRouter(prefix="/files", tags=["files"])
logger = get_logger("files_api")


def _stream_and_close(stream) -> Iterator[bytes]:
    try:
        while True:
            chunk = stream.read(64 * 1024)
            if not chunk:
                break
            yield chunk
    finally:
        stream.close()


@router.get("/storage/status")
async def storage_status(
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Authenticated storage status check (never exposes local drive paths or secrets)."""
    return get_storage_status()


@router.post("/upload", response_model=StoredFileResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StoredFileResponse:
    """Upload a private file through StorageService and save metadata in DB."""
    correlation_id = getattr(request.state, "correlation_id", None)
    service = FileService(session)
    max_bytes = service.max_upload_bytes
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds maximum allowed size limit.",
        )

    try:
        record = await service.save_upload(
            user_id=current_user.id,
            filename=file.filename or "upload",
            content_type=file.content_type,
            content=content,
        )
        return StoredFileResponse.model_validate(record)
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except OSError as exc:
        logger.error(
            "file_upload_storage_unavailable",
            correlation_id=correlation_id,
            error_category="storage_unavailable",
            error=type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="File storage is temporarily unavailable. Please try again later.",
        ) from exc


@router.get("", response_model=StoredFileListResponse)
async def list_files(
    category: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StoredFileListResponse:
    """List files owned by the authenticated user."""
    service = FileService(session)
    records = await service.list_files(current_user.id, category=category)
    return StoredFileListResponse(
        files=[StoredFileResponse.model_validate(r) for r in records],
        total=len(records),
    )


@router.get("/{file_id}", response_model=StoredFileResponse)
async def get_file_metadata(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StoredFileResponse:
    """Retrieve metadata for a file owned by the authenticated user."""
    service = FileService(session)
    try:
        record = await service.get_metadata(current_user.id, file_id)
        return StoredFileResponse.model_validate(record)
    except FileNotFoundError_ as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{file_id}/download")
async def download_file(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Authenticate, verify ownership, and securely stream the stored file."""
    service = FileService(session)
    try:
        record, stream = await service.retrieve_file(current_user.id, file_id)
    except FileNotFoundError_ as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    safe_download_name = record.original_filename.replace('"', "_")
    headers = {
        "Content-Disposition": f'attachment; filename="{safe_download_name}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    return StreamingResponse(
        _stream_and_close(stream),
        media_type=record.mime_type,
        headers=headers,
    )


@router.delete("/{file_id}")
async def delete_file(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Verify ownership, delete physical file, and mark metadata deleted."""
    service = FileService(session)
    try:
        record = await service.delete_file(current_user.id, file_id)
        return {
            "success": True,
            "file_id": str(record.id),
            "availability_status": record.availability_status,
        }
    except FileNotFoundError_ as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
