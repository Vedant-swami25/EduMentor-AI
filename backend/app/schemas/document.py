from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    status: str
    message: str


class DocumentPageResponse(BaseModel):
    id: UUID
    document_id: UUID
    page_number: int
    extracted_text: str | None
    ocr_applied: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentSectionResponse(BaseModel):
    id: UUID
    document_id: UUID
    parent_section_id: UUID | None
    title: str
    level: int
    start_page: int
    end_page: int | None
    order_idx: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentChunkResponse(BaseModel):
    id: UUID
    document_id: UUID
    section_id: UUID | None
    page_number: int
    chunk_index: int
    content: str
    token_count: int
    has_embedding: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentProcessingJobResponse(BaseModel):
    id: UUID
    document_id: UUID
    stage: str
    status: str
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentResponse(BaseModel):
    id: UUID
    user_id: UUID
    original_filename: str
    mime_type: str
    file_size: int
    storage_key: str
    page_count: int | None
    processing_status: str
    processing_error: str | None
    extracted_text_available: bool
    created_at: datetime
    updated_at: datetime
    pages: list[DocumentPageResponse] = []
    sections: list[DocumentSectionResponse] = []
    chunks: list[DocumentChunkResponse] = []
    processing_jobs: list[DocumentProcessingJobResponse] = []

    model_config = ConfigDict(from_attributes=True)


class DocumentListItem(BaseModel):
    id: UUID
    original_filename: str
    mime_type: str
    file_size: int
    page_count: int | None
    processing_status: str
    extracted_text_available: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    documents: list[DocumentListItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class DocumentAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", pattern="^(en|hi|hinglish|mr)$")


class SourceCitation(BaseModel):
    document_id: UUID
    document_name: str
    page_number: int
    section_title: str | None = None
    chapter_title: str | None = None
    chunk_preview: str


class DocumentAskResponse(BaseModel):
    answer: str
    sources: list[SourceCitation]
    grounded: bool
    language: str


class DocumentProcessRequest(BaseModel):
    """Request to re-trigger document processing."""
    pass
