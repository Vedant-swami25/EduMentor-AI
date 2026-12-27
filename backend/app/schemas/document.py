from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID

from app.db.models.document import ProcessingStatus, ProcessingStage, JobStatus


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    status: str
    message: str


class DocumentPageResponse(BaseModel):
    id: UUID
    document_id: UUID
    page_number: int
    extracted_text: Optional[str]
    ocr_applied: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentSectionResponse(BaseModel):
    id: UUID
    document_id: UUID
    parent_section_id: Optional[UUID]
    title: str
    level: int
    start_page: int
    end_page: Optional[int]
    order_idx: int
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentChunkResponse(BaseModel):
    id: UUID
    document_id: UUID
    section_id: Optional[UUID]
    page_number: int
    chunk_index: int
    content: str
    token_count: int
    has_embedding: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentProcessingJobResponse(BaseModel):
    id: UUID
    document_id: UUID
    stage: str
    status: str
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    id: UUID
    user_id: UUID
    original_filename: str
    mime_type: str
    file_size: int
    storage_key: str
    page_count: Optional[int]
    processing_status: str
    processing_error: Optional[str]
    extracted_text_available: bool
    created_at: datetime
    updated_at: datetime
    pages: List[DocumentPageResponse] = []
    sections: List[DocumentSectionResponse] = []
    chunks: List[DocumentChunkResponse] = []
    processing_jobs: List[DocumentProcessingJobResponse] = []

    class Config:
        from_attributes = True


class DocumentListItem(BaseModel):
    id: UUID
    original_filename: str
    mime_type: str
    file_size: int
    page_count: Optional[int]
    processing_status: str
    extracted_text_available: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    documents: List[DocumentListItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class DocumentAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", pattern="^(en|hi|hinglish)$")


class SourceCitation(BaseModel):
    document_id: UUID
    document_name: str
    page_number: int
    section_title: Optional[str] = None
    chapter_title: Optional[str] = None
    chunk_preview: str


class DocumentAskResponse(BaseModel):
    answer: str
    sources: List[SourceCitation]
    grounded: bool
    language: str


class DocumentProcessRequest(BaseModel):
    """Request to re-trigger document processing."""
    pass