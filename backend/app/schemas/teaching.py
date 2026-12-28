from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.ai.teaching.lesson_planner import AnswerSource, LanguageCode, LearningMode


class TeachingDocumentSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    level: int
    section_type: str
    start_page: int
    end_page: int | None = None
    uncertain: bool
    order_idx: int


class TeachingDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    stored_file_id: UUID
    title: str
    mime_type: str
    page_count: int
    status: str
    ocr_required: bool
    ocr_used: bool
    error_message: str | None = None
    structure_json: dict[str, Any] = Field(default_factory=dict)
    chunk_count: int = 0
    embedded_chunk_count: int = 0
    is_duplicate: bool = False
    created_at: datetime
    updated_at: datetime


class TeachingDocumentListResponse(BaseModel):
    documents: list[TeachingDocumentResponse]
    total: int
    page: int
    page_size: int


class GenerateLessonRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=250)
    mode: LearningMode = "basic_overview"
    language: LanguageCode = "en"
    document_id: UUID | None = None
    answer_source: AnswerSource = "general_knowledge"
    exam_details: str | None = Field(default=None, max_length=300)


class AskQuestionRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    answer_source: AnswerSource = "document_only"
    document_ids: list[UUID] = Field(default_factory=list)
    language: LanguageCode = "en"


class OrchestratorAPIResponse(BaseModel):
    success: bool
    data: dict[str, Any] = Field(default_factory=dict)
    providers_used: list[str] = Field(default_factory=list)
    grounded: bool = False
    error: str | None = None
    error_code: str | None = None


class TeachingLessonSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    topic: str
    mode: str
    language: str
    answer_source: str
    document_id: UUID | None = None
    grounded: bool
    completed: bool
    created_at: datetime


class TeachingLessonDetail(TeachingLessonSummary):
    exam_details: str | None = None
    lesson_json: dict[str, Any]
    sources_json: list[dict[str, Any]] = Field(default_factory=list)
    providers_used_json: list[str] = Field(default_factory=list)


class LessonMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    answer_source: AnswerSource = "hybrid"
    language: LanguageCode = "en"


class LessonMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    role: str
    intent: str
    content: str
    sources_json: list[dict[str, Any]] = Field(default_factory=list)
    grounded: bool = False
    error_code: str | None = None
    created_at: datetime
