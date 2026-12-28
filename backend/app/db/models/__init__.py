from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.connection import Base
from app.db.models.enums import BoardType, EducationLevel
from app.db.models.media import (
    AudioAsset,
    AvatarConfiguration,
    LessonSegment,
    MediaGenerationJob,
    TTSUsageRecord,
    VideoAsset,
)
from app.db.models.phase4 import (
    AnswerEvaluation,
    Assessment,
    AssessmentQuestion,
    AssessmentResult,
    AssessmentSubmission,
    ConceptPerformanceEvent,
    LearningCheckpoint,
    MisconceptionRecord,
    RecoveryAttempt,
    RecoverySession,
    StudentResponse,
)
from app.db.models.phase5 import (
    ConceptRelationship,
    LearningRoadmap,
    RoadmapItem,
)
from app.db.models.stored_file import StoredFile
from app.db.models.student_profile import (
    StudentPreference,
    StudentProfile,
    StudentStrongSubject,
    StudentSubject,
    StudentWeakSubject,
)
from app.db.models.teaching import (
    AIUsageLog,
    LessonMessage,
    TeachingDocument,
    TeachingDocumentChunk,
    TeachingDocumentPage,
    TeachingDocumentSection,
    TeachingLesson,
)
from app.db.models.textbook import (
    Textbook,
    TextbookChapter,
    TextbookSource,
    TextbookSyncLog,
)
from app.db.models.user import PasswordResetToken, RefreshToken, User

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Board(Base):
    """Education board (CBSE, ICSE, STATE_BOARD, OTHER)."""

    __tablename__ = "boards"

    code: Mapped[BoardType] = mapped_column(SQLEnum(BoardType, name="board_type"), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    states: Mapped[list["State"]] = relationship(
        "State", back_populates="board", cascade="all, delete-orphan"
    )
    classes: Mapped[list["ClassLevel"]] = relationship(
        "ClassLevel", back_populates="board", cascade="all, delete-orphan"
    )


class State(Base):
    """Configurable state/UT list for State Board."""

    __tablename__ = "states"

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    board_code: Mapped[BoardType] = mapped_column(
        SQLEnum(BoardType, name="board_type"),
        ForeignKey("boards.code", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    board: Mapped["Board"] = relationship("Board", back_populates="states")

    __table_args__ = (Index("ix_states_board_code", "board_code"),)


class ClassLevel(Base):
    """Class level (1–12) for a board."""

    __tablename__ = "classes"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    board_code: Mapped[BoardType] = mapped_column(
        SQLEnum(BoardType, name="board_type"),
        ForeignKey("boards.code", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    board: Mapped["Board"] = relationship("Board", back_populates="classes")
    subjects: Mapped[list["Subject"]] = relationship(
        "Subject", back_populates="class_level", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("level", "board_code", name="uq_class_board"),
        Index("ix_classes_board_code", "board_code"),
    )


class Subject(Base):
    """Subject for a class, board, and optional state."""

    __tablename__ = "subjects"

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    class_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False
    )
    state_code: Mapped[str | None] = mapped_column(
        String(50), ForeignKey("states.code", ondelete="SET NULL"), nullable=True
    )
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    class_level: Mapped["ClassLevel"] = relationship("ClassLevel", back_populates="subjects")
    chapters: Mapped[list["Chapter"]] = relationship(
        "Chapter", back_populates="subject", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_subjects_class_id", "class_id"),
        Index("ix_subjects_state_code", "state_code"),
    )


class Chapter(Base):
    """Chapter within a subject."""

    __tablename__ = "chapters"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    subject_code: Mapped[str] = mapped_column(
        String(50), ForeignKey("subjects.code", ondelete="CASCADE"), nullable=False
    )
    order_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    subject: Mapped["Subject"] = relationship("Subject", back_populates="chapters")
    topics: Mapped[list["Topic"]] = relationship(
        "Topic", back_populates="chapter", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("code", "subject_code", name="uq_chapter_subject"),
        Index("ix_chapters_subject_code", "subject_code"),
    )


class Topic(Base):
    """Topic within a chapter."""

    __tablename__ = "topics"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    chapter_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    order_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    chapter: Mapped["Chapter"] = relationship("Chapter", back_populates="topics")
    concepts: Mapped[list["Concept"]] = relationship(
        "Concept", back_populates="topic", cascade="all, delete-orphan"
    )
    student_progress: Mapped[list["StudentTopicProgress"]] = relationship(
        "StudentTopicProgress", back_populates="topic", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("code", "chapter_id", name="uq_topic_chapter"),
        Index("ix_topics_chapter_id", "chapter_id"),
    )


class Concept(Base):
    """Concept within a topic."""

    __tablename__ = "concepts"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    topic_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False
    )
    order_idx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    topic: Mapped["Topic"] = relationship("Topic", back_populates="concepts")
    prerequisites: Mapped[list["ConceptPrerequisite"]] = relationship(
        "ConceptPrerequisite",
        foreign_keys="ConceptPrerequisite.concept_id",
        back_populates="concept",
        cascade="all, delete-orphan",
    )
    dependents: Mapped[list["ConceptPrerequisite"]] = relationship(
        "ConceptPrerequisite",
        foreign_keys="ConceptPrerequisite.prerequisite_concept_id",
        back_populates="prerequisite_concept",
        cascade="all, delete-orphan",
    )
    student_mastery: Mapped[list["StudentConceptMastery"]] = relationship(
        "StudentConceptMastery", back_populates="concept", cascade="all, delete-orphan"
    )
    misconceptions: Mapped[list["Misconception"]] = relationship(
        "Misconception", back_populates="concept", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("code", "topic_id", name="uq_concept_topic"),
        Index("ix_concepts_topic_id", "topic_id"),
    )


class ConceptPrerequisite(Base):
    """Prerequisite relationship between concepts (DAG foundation for Phase 5)."""

    __tablename__ = "concept_prerequisites"

    concept_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True
    )
    prerequisite_concept_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    concept: Mapped["Concept"] = relationship(
        "Concept",
        foreign_keys=[concept_id],
        back_populates="prerequisites",
    )
    prerequisite_concept: Mapped["Concept"] = relationship(
        "Concept",
        foreign_keys=[prerequisite_concept_id],
        back_populates="dependents",
    )

    __table_args__ = (Index("ix_concept_prereqs_prereq", "prerequisite_concept_id"),)


class StudentTopicProgress(Base):
    """Student's progress on a topic (populated in future phases)."""

    __tablename__ = "student_topic_progress"

    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    topic_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(50), default="not_started", nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="topic_progress"
    )
    topic: Mapped["Topic"] = relationship("Topic", back_populates="student_progress")

    __table_args__ = (Index("ix_student_topic_progress_student", "student_profile_id"),)


class StudentConceptMastery(Base):
    """Student's mastery level for a concept (populated in Phase 4+)."""

    __tablename__ = "student_concept_mastery"

    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    concept_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True
    )
    mastery_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_assessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    assessment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="concept_mastery"
    )
    concept: Mapped["Concept"] = relationship("Concept", back_populates="student_mastery")

    __table_args__ = (Index("ix_student_concept_mastery_student", "student_profile_id"),)


class Misconception(Base):
    """Student misconception about a concept (populated in Phase 4+)."""

    __tablename__ = "misconceptions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    student_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile", back_populates="misconceptions"
    )
    concept: Mapped["Concept"] = relationship("Concept", back_populates="misconceptions")

    __table_args__ = (
        Index("ix_misconceptions_student", "student_profile_id"),
        Index("ix_misconceptions_concept", "concept_id"),
    )


class LearningEvent(Base):
    """Append-only event log for student activity and future analytics."""

    __tablename__ = "learning_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSONVariant, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    user: Mapped["User"] = relationship("User", back_populates="learning_events")

    __table_args__ = (
        Index("ix_learning_events_user_type", "user_id", "event_type"),
        Index("ix_learning_events_created", "created_at"),
    )


__all__ = [
    "EducationLevel",
    "BoardType",
    "User",
    "RefreshToken",
    "PasswordResetToken",
    "StudentProfile",
    "StudentSubject",
    "StudentStrongSubject",
    "StudentWeakSubject",
    "StudentPreference",
    "Board",
    "State",
    "ClassLevel",
    "Subject",
    "Chapter",
    "Topic",
    "Concept",
    "ConceptPrerequisite",
    "StudentTopicProgress",
    "StudentConceptMastery",
    "Misconception",
    "LearningEvent",
    "StoredFile",
    "TeachingDocument",
    "TeachingDocumentPage",
    "TeachingDocumentSection",
    "TeachingDocumentChunk",
    "TeachingLesson",
    "LessonMessage",
    "AIUsageLog",
    "AvatarConfiguration",
    "AudioAsset",
    "LessonSegment",
    "VideoAsset",
    "MediaGenerationJob",
    "TTSUsageRecord",
    "LearningCheckpoint",
    "StudentResponse",
    "AnswerEvaluation",
    "MisconceptionRecord",
    "RecoverySession",
    "RecoveryAttempt",
    "Assessment",
    "AssessmentQuestion",
    "AssessmentSubmission",
    "AssessmentResult",
    "ConceptPerformanceEvent",
    "ConceptRelationship",
    "LearningRoadmap",
    "RoadmapItem",
    "TextbookSource",
    "Textbook",
    "TextbookChapter",
    "TextbookSyncLog",
]
