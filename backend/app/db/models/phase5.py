"""Phase 5 SQLAlchemy models: Concept Relationships (extending ConceptPrerequisite),
Personalized Learning Roadmaps, and Ordered Roadmap Items.

Reuses existing ``concepts``, ``concept_prerequisites``, ``student_concept_mastery``,
``concept_performance_events``, ``misconception_records``, ``recovery_sessions``,
and ``learning_events`` tables without duplication.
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


class ConceptRelationship(Base):
    """Typed directed relationships complementing ``concept_prerequisites``."""

    __tablename__ = "concept_relationships"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_concept_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False
    )
    target_concept_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False
    )
    relation_type: Mapped[str] = mapped_column(String(32), default="related", nullable=False)
    # prerequisite | sub_concept | related
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "source_concept_id",
            "target_concept_id",
            "relation_type",
            name="uq_concept_rel_edge",
        ),
        Index("ix_concept_rel_source", "source_concept_id"),
        Index("ix_concept_rel_target", "target_concept_id"),
    )


class LearningRoadmap(Base):
    """Per-student persisted adaptive learning roadmap updated incrementally."""

    __tablename__ = "learning_roadmaps"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    available_minutes_per_day: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    time_scenario: Mapped[str] = mapped_column(String(32), default="sufficient", nullable=False)
    # sufficient | limited | very_limited | abundant
    priority_mode: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # exam_prep | revision | high_priority | multi_session
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommended_next_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (Index("ix_learning_roadmaps_user_id", "user_id"),)


class RoadmapItem(Base):
    """Single prioritized concept node inside a student's personalized roadmap."""

    __tablename__ = "roadmap_items"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_roadmaps.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True
    )
    concept_label: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    chapter_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    topic_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    category: Mapped[str] = mapped_column(String(32), default="upcoming", nullable=False)
    # completed | current | upcoming | prerequisite | weak | needs_revision | recommended | mastered
    learning_status: Mapped[str] = mapped_column(
        String(32), default="not_started", nullable=False
    )
    priority_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    locked_by_prerequisites_json: Mapped[list] = mapped_column(
        JSONVariant, default=list, nullable=False
    )
    postponed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    order_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_roadmap_items_roadmap_id", "roadmap_id"),
        Index("ix_roadmap_items_user_id", "user_id"),
    )
