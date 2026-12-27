from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class StoredFileResponse(BaseModel):
    """Public metadata representation — never contains absolute filesystem paths."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    original_filename: str
    stored_filename: str
    storage_key: str
    file_category: str
    mime_type: str
    file_size: int
    storage_backend: str
    processing_status: str
    availability_status: str
    created_at: datetime
    updated_at: datetime


class StoredFileListResponse(BaseModel):
    files: list[StoredFileResponse]
    total: int
