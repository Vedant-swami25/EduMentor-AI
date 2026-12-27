from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.db.models.enums import BoardType


class BoardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: BoardType
    name: str
    description: str | None = None


class StateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    board_code: BoardType


class ClassLevelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    level: int
    board_code: BoardType


class SubjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    category: str | None = None
    class_id: UUID
    state_code: str | None = None
    is_sample: bool = True


class SubjectListResponse(BaseModel):
    subjects: list[SubjectResponse]
    used_state_fallback: bool = False
    is_sample_data: bool = True


class ChapterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    subject_code: str
    order_idx: int
    is_sample: bool = True


class TopicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    chapter_id: UUID
    order_idx: int
    is_sample: bool = True


class ConceptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    topic_id: UUID
    order_idx: int
    is_sample: bool = True
