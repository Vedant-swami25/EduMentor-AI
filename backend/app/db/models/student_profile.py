from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.connection import Base
from app.db.models.enums import BoardType, EducationLevel

if TYPE_CHECKING:
    from app.db.models import Misconception, StudentConceptMastery, StudentTopicProgress
    from app.db.models.user import User

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StudentProfile(Base):
    """Student onboarding profile."""

    __tablename__ = "student_profiles"

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    education_level: Mapped[EducationLevel] = mapped_column(
        SQLEnum(
            EducationLevel,
            name="education_level",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
    )
    board: Mapped[BoardType | None] = mapped_column(
        SQLEnum(BoardType, name="board_type"), nullable=True
    )
    board_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    theme_preference: Mapped[str] = mapped_column(String(20), default="system", nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="student_profile")
    enrolled_subjects: Mapped[list["StudentSubject"]] = relationship(
        "StudentSubject", back_populates="student_profile", cascade="all, delete-orphan"
    )
    strong_subjects: Mapped[list["StudentStrongSubject"]] = relationship(
        "StudentStrongSubject", back_populates="student_profile", cascade="all, delete-orphan"
    )
    weak_subjects: Mapped[list["StudentWeakSubject"]] = relationship(
        "StudentWeakSubject", back_populates="student_profile", cascade="all, delete-orphan"
    )
    preferences: Mapped[Optional["StudentPreference"]] = relationship(
        "StudentPreference",
        back_populates="student_profile",
        uselist=False,
        cascade="all, delete-orphan",
    )
    topic_progress: Mapped[list["StudentTopicProgress"]] = relationship(
        "StudentTopicProgress", back_populates="student_profile", cascade="all, delete-orphan"
    )
    concept_mastery: Mapped[list["StudentConceptMastery"]] = relationship(
        "StudentConceptMastery", back_populates="student_profile", cascade="all, delete-orphan"
    )
    misconceptions: Mapped[list["Misconception"]] = relationship(
        "Misconception", back_populates="student_profile", cascade="all, delete-orphan"
    )


class StudentSubject(Base):
    """Subjects enrolled by a student during onboarding."""

    __tablename__ = "student_subjects"

    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    subject_code: Mapped[str] = mapped_column(
        String(50), ForeignKey("subjects.code", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="enrolled_subjects"
    )

    __table_args__ = (Index("ix_student_subjects_student", "student_profile_id"),)


class StudentStrongSubject(Base):
    """Student's strong subjects."""

    __tablename__ = "student_strong_subjects"

    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    subject_code: Mapped[str] = mapped_column(String(50), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="strong_subjects"
    )


class StudentWeakSubject(Base):
    """Student's weak subjects."""

    __tablename__ = "student_weak_subjects"

    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    subject_code: Mapped[str] = mapped_column(String(50), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="weak_subjects"
    )


class StudentPreference(Base):
    """Normalized personalization preferences for future AI phases."""

    __tablename__ = "student_preferences"

    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    preferred_language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    theme_preference: Mapped[str] = mapped_column(String(20), default="system", nullable=False)
    learning_objectives: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    teaching_style: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    available_learning_time: Mapped[str] = mapped_column(
        String(50), default="30_minutes", nullable=False
    )
    custom_learning_time: Mapped[int | None] = mapped_column(Integer, nullable=True)
    desired_depth: Mapped[str] = mapped_column(String(50), default="standard", nullable=False)
    existing_knowledge: Mapped[str] = mapped_column(String(50), default="beginner", nullable=False)
    additional_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="preferences"
    )
