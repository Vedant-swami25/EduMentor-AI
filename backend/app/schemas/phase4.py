from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CheckpointPublicResponse(BaseModel):
    """Student-safe checkpoint view (never leaks expected_answer before answering!)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID
    segment_id: UUID | None = None
    concept_id: UUID | None = None
    order_idx: int
    timestamp_sec: float | None = None
    concept_label: str
    question: str
    question_type: str
    options_json: list[str] = Field(default_factory=list)
    difficulty: str
    max_marks: float
    required: bool
    # Persisted student progress (populated on GET so page reloads never lose progress)
    answered: bool = False
    latest_answer: str | None = None
    correctness_status: str | None = None
    feedback: str | None = None
    correct_explanation: str | None = None


class SubmitCheckpointRequest(BaseModel):
    checkpoint_id: UUID
    answer_text: str = Field(..., max_length=4000)
    language: str = Field(default="en", max_length=20)
    prevent_duplicate: bool = False


class StandaloneEvaluateRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    question_type: str = Field(default="short_text", max_length=40)
    student_answer: str = Field(..., max_length=4000)
    expected_answer: str = Field(..., max_length=2000)
    max_score: float = Field(default=1.0, gt=0, le=100)
    tolerance: float = Field(default=0.02, ge=0, le=1.0)
    language: str = Field(default="en", max_length=20)


class SubmitRecoveryAttemptRequest(BaseModel):
    session_id: UUID
    attempt_id: UUID
    student_answer: str = Field(..., min_length=1, max_length=4000)
    language: str = Field(default="en", max_length=20)


class CreateAssessmentRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=250)
    assessment_type: str = Field(default="topic", max_length=40)
    difficulty: str = Field(default="medium", max_length=20)
    lesson_id: UUID | None = None
    subject_code: str | None = Field(default=None, max_length=64)
    question_count: int = Field(default=5, ge=5, le=25)
    marks_per_question: int = Field(default=2, ge=1, le=5)
    time_limit_minutes: int | None = Field(default=None, ge=1, le=180)
    language: str = Field(default="en", max_length=20)

    def validate_count_step(self) -> int:
        if self.question_count not in {5, 10, 15, 20, 25}:
            raise ValueError("Number of questions must be 5, 10, 15, 20, or 25.")
        return self.question_count


class AssessmentQuestionPublic(BaseModel):
    """Student-safe assessment question (hides expected_answer & rubric until evaluated)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_idx: int
    concept_label: str
    question_type: str
    question_text: str
    options_json: list[str] = Field(default_factory=list)
    marks: float


class AssessmentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lesson_id: UUID | None = None
    subject_code: str | None = None
    topic: str
    assessment_type: str
    difficulty: str
    learning_mode: str
    language: str
    total_marks: float
    time_limit_minutes: int | None = None
    unlocked: bool
    unlock_reason: str
    status: str
    started_at: datetime | None = None
    submitted_at: datetime | None = None
    created_at: datetime


class AssessmentDetail(AssessmentSummary):
    questions: list[AssessmentQuestionPublic] = Field(default_factory=list)


class SubmitAssessmentRequest(BaseModel):
    """Note: intentionally rejects any client-supplied score/marks fields via extra='forbid'."""

    model_config = ConfigDict(extra="forbid")

    answers: dict[str, str]
    idempotency_key: str = Field(..., min_length=4, max_length=128)


class AssessmentResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assessment_id: UUID
    total_score: float
    max_score: float
    percentage: float
    correct_count: int
    partial_count: int
    incorrect_count: int
    concept_breakdown_json: dict[str, Any] = Field(default_factory=dict)
    strong_concepts_json: list[str] = Field(default_factory=list)
    weak_concepts_json: list[str] = Field(default_factory=list)
    recommendations_json: list[str] = Field(default_factory=list)
    question_reviews_json: list[dict[str, Any]] = Field(default_factory=list)
    was_duplicate: bool = False
    evaluated_at: datetime
