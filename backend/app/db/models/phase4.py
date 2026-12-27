"""Phase 4 SQLAlchemy models: Interactive Checkpoints, Append-Only Student Responses,
Evaluations, Probabilistic Misconception Records, Adaptive Recovery (max 3 attempts),
Assessments, Idempotent Submissions, Results, and Concept Performance Evidence.

Reuses existing ``student_topic_progress``, ``student_concept_mastery``,
``misconceptions``, and ``learning_events`` tables without duplication.
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.connection import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LearningCheckpoint(Base):
    """Interactive knowledge checkpoint attached to a lesson & optional video timestamp."""

    __tablename__ = "learning_checkpoints"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    lesson_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
        nullable=False,
    )
    segment_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lesson_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    order_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    timestamp_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    concept_label: Mapped[str] = mapped_column(String(200), default="General", nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(40), default="mcq", nullable=False)
    # mcq | single_word | numerical | short_text | explanation | formula | conceptual_reasoning | true_false | fill_blank
    options_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)
    evaluation_criteria: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tolerance: Mapped[float] = mapped_column(Float, default=0.02, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_learning_checkpoints_lesson_id", "lesson_id"),
        Index("ix_learning_checkpoints_user_id", "user_id"),
    )


class StudentResponse(Base):
    """Append-only student response record (never overwrites prior attempts)."""

    __tablename__ = "student_responses"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    checkpoint_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_checkpoints.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_student_responses_checkpoint_user", "checkpoint_id", "user_id"),
        Index("ix_student_responses_user_id", "user_id"),
    )


class AnswerEvaluation(Base):
    """Structured backend evaluation linked to a StudentResponse."""

    __tablename__ = "answer_evaluations"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    response_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_responses.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    checkpoint_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_checkpoints.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    score: Mapped[float] = mapped_column(Float, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, nullable=False)
    correctness_status: Mapped[str] = mapped_column(String(24), nullable=False)
    # correct | partial | incorrect | unclear
    feedback: Mapped[str] = mapped_column(Text, nullable=False)
    correct_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    missing_concepts_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    suggested_next_action: Mapped[str] = mapped_column(String(64), default="continue", nullable=False)
    evaluation_method: Mapped[str] = mapped_column(
        String(40), default="deterministic", nullable=False
    )
    rubric_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (Index("ix_answer_evaluations_user_id", "user_id"),)


class MisconceptionRecord(Base):
    """Probabilistic misconception diagnosis with explicit confidence levels."""

    __tablename__ = "misconception_records"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    evaluation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("answer_evaluations.id", ondelete="SET NULL"),
        nullable=True,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    concept_label: Mapped[str] = mapped_column(String(200), nullable=False)
    student_answer: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)
    error_category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(16), nullable=False)
    # high | medium | low
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    clarifying_question: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_strategy: Mapped[str] = mapped_column(
        String(64), default="simpler_explanation", nullable=False
    )
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_misconception_records_user_id", "user_id"),
        Index("ix_misconception_records_concept", "user_id", "concept_label"),
    )


class RecoverySession(Base):
    """Adaptive recovery workflow capped at 3 attempts per checkpoint/concept."""

    __tablename__ = "recovery_sessions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    checkpoint_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_checkpoints.id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    concept_label: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    # active | resolved | needs_revision
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    strategies_used_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    prerequisite_recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_recovery_sessions_user_id", "user_id"),
        Index("ix_recovery_sessions_checkpoint", "checkpoint_id", "user_id"),
    )


class RecoveryAttempt(Base):
    """Single alternative explanation + recovery question attempt inside a session."""

    __tablename__ = "recovery_attempts"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("recovery_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    strategy: Mapped[str] = mapped_column(String(64), nullable=False)
    alternative_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recovery_question: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)
    student_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    correctness_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("session_id", "attempt_number", name="uq_recovery_attempt_num"),
        Index("ix_recovery_attempts_session_id", "session_id"),
    )


class Assessment(Base):
    """Backend-enforced assessment with unlock rules & optional time limit."""

    __tablename__ = "assessments"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    lesson_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("teaching_lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    topic: Mapped[str] = mapped_column(String(300), nullable=False)
    assessment_type: Mapped[str] = mapped_column(String(40), default="topic", nullable=False)
    # topic | chapter | subject | mixed | practice | final_topic
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    learning_mode: Mapped[str] = mapped_column(String(32), default="basic_overview", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    total_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unlocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unlock_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="locked", nullable=False)
    # locked | available | in_progress | submitted | evaluated
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_assessments_user_id", "user_id"),
        Index("ix_assessments_lesson_id", "lesson_id"),
    )


class AssessmentQuestion(Base):
    """Question belonging to an assessment (expected answers stay server-side!)."""

    __tablename__ = "assessment_questions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    assessment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    order_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    concept_label: Mapped[str] = mapped_column(String(200), default="General", nullable=False)
    question_type: Mapped[str] = mapped_column(String(40), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)
    rubric: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tolerance: Mapped[float] = mapped_column(Float, default=0.02, nullable=False)
    marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    __table_args__ = (
        UniqueConstraint("assessment_id", "order_idx", name="uq_assessment_question_idx"),
        Index("ix_assessment_questions_assessment_id", "assessment_id"),
    )


class AssessmentSubmission(Base):
    """Idempotent student assessment submission (never trusts client-provided marks)."""

    __tablename__ = "assessment_submissions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    assessment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    answers_json: Mapped[dict] = mapped_column(JSONVariant, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("assessment_id", "user_id", "idempotency_key", name="uq_assessment_sub_idem"),
        Index("ix_assessment_submissions_user_id", "user_id"),
    )


class AssessmentResult(Base):
    """Server-computed assessment score, concept breakdown & review explanations."""

    __tablename__ = "assessment_results"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    submission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessment_submissions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    assessment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    partial_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    concept_breakdown_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    strong_concepts_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    weak_concepts_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    recommendations_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    question_reviews_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_assessment_results_user_id", "user_id"),
        Index("ix_assessment_results_assessment_id", "assessment_id"),
    )


class ConceptPerformanceEvent(Base):
    """Immutable evidence stream powering multi-signal mastery computation."""

    __tablename__ = "concept_performance_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    concept_label: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # lesson_completed | checkpoint | recovery | assessment
    score: Mapped[float] = mapped_column(Float, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, nullable=False)
    correctness_status: Mapped[str] = mapped_column(String(24), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_concept_perf_user_label", "user_id", "concept_label"),
        Index("ix_concept_perf_created_at", "created_at"),
    )
