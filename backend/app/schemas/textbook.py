"""Pydantic schemas for the centralized Textbook Library."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AccessType = Literal[
    "official_external_link",
    "authorized_pdf",
    "authorized_embedded_reader",
    "publisher_purchase_link",
    "metadata_only",
]


class TextbookSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    board_code: str
    state_code: str | None = None
    name: str
    official_url: str
    catalog_url: str | None = None
    integration_status: str
    copyright_summary: str
    redistribution_allowed: bool
    embedding_allowed: bool
    automated_sync_allowed: bool
    is_active: bool
    last_synced_at: datetime | None = None
    last_sync_status: str | None = None
    last_sync_error: str | None = None


class TextbookChapterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    textbook_id: UUID
    chapter_number: int
    title: str
    description: str | None = None
    topics_json: list[str] = Field(default_factory=list)
    official_chapter_url: str | None = None
    start_page: int | None = None
    is_sample: bool = False


class TextbookSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_code: str
    board_code: str
    state_code: str | None = None
    class_level: int
    subject_code: str | None = None
    subject_name: str
    medium: str
    title: str
    edition: str | None = None
    syllabus_year: str | None = None
    publisher: str | None = None
    cover_image_url: str | None = None
    source_name: str
    official_source_url: str
    document_url: str | None = None
    access_type: str
    copyright_status: str
    redistribution_allowed: bool
    embedding_allowed: bool
    download_allowed: bool
    chapter_count: int | None = None
    availability_status: str
    metadata_verified_at: datetime | None = None
    last_checked_at: datetime | None = None


class TextbookDetailResponse(TextbookSummaryResponse):
    chapters: list[TextbookChapterResponse] = Field(default_factory=list)


class TextbookListResponse(BaseModel):
    items: list[TextbookSummaryResponse]
    total: int
    page: int
    page_size: int
    available_mediums: list[str] = Field(default_factory=list)
    available_years: list[str] = Field(default_factory=list)


class AdminCreateSourceRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    board_code: Literal["CBSE", "ICSE", "STATE_BOARD"]
    state_code: str | None = Field(default=None, max_length=16)
    name: str = Field(..., min_length=2, max_length=200)
    official_url: str = Field(..., min_length=8, max_length=500)
    catalog_url: str | None = Field(default=None, max_length=500)
    integration_status: Literal["verified", "registry_only", "unavailable"] = "registry_only"
    copyright_summary: str = Field(..., min_length=5)
    redistribution_allowed: bool = False
    embedding_allowed: bool = False
    automated_sync_allowed: bool = False


class AdminUpdateSourceRequest(BaseModel):
    official_url: str | None = Field(default=None, max_length=500)
    catalog_url: str | None = Field(default=None, max_length=500)
    integration_status: Literal["verified", "registry_only", "unavailable"] | None = None
    copyright_summary: str | None = None
    redistribution_allowed: bool | None = None
    embedding_allowed: bool | None = None
    automated_sync_allowed: bool | None = None
    is_active: bool | None = None


class AdminUpsertTextbookRequest(BaseModel):
    source_code: str = Field(..., min_length=2, max_length=64)
    external_key: str = Field(..., min_length=2, max_length=160)
    board_code: Literal["CBSE", "ICSE", "STATE_BOARD"]
    state_code: str | None = Field(default=None, max_length=16)
    class_level: int = Field(..., ge=1, le=12)
    subject_code: str | None = None
    subject_name: str = Field(..., min_length=1, max_length=120)
    medium: str = Field(default="English", max_length=64)
    title: str = Field(..., min_length=2, max_length=300)
    edition: str | None = None
    syllabus_year: str | None = None
    publisher: str | None = None
    source_name: str
    official_source_url: str
    document_url: str | None = None
    access_type: AccessType = "official_external_link"
    copyright_status: str
    redistribution_allowed: bool = False
    embedding_allowed: bool = False
    download_allowed: bool = False
    availability_status: Literal["available", "link_verified", "unverified", "unavailable"] = (
        "link_verified"
    )


class SyncResultResponse(BaseModel):
    source_code: str
    status: str
    items_checked: int
    items_added: int
    items_updated: int
    items_marked_unavailable: int
    error_message: str | None = None
