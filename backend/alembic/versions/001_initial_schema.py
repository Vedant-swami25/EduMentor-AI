"""Initial schema with core tables

Revision ID: 001_initial_schema
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create ENUM types idempotently, then pass create_type=False to create_table
    education_level_enum = postgresql.ENUM(
        "class_1", "class_2", "class_3", "class_4", "class_5", "class_6",
        "class_7", "class_8", "class_9", "class_10", "class_11", "class_12", "others",
        name="education_level",
        create_type=False,
    )
    education_level_enum.create(op.get_bind(), checkfirst=True)

    board_type_enum = postgresql.ENUM(
        "CBSE", "ICSE", "STATE_BOARD", "OTHER",
        name="board_type",
        create_type=False,
    )
    board_type_enum.create(op.get_bind(), checkfirst=True)

    # users table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), unique=True, nullable=False, index=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("is_active", sa.Boolean(), default=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # boards table
    op.create_table(
        "boards",
        sa.Column("code", board_type_enum, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
    )

    # states table
    op.create_table(
        "states",
        sa.Column("code", sa.String(50), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("board_code", board_type_enum, sa.ForeignKey("boards.code", ondelete="CASCADE"), nullable=False),
    )
    op.create_index("ix_states_board_code", "states", ["board_code"])

    # classes table
    op.create_table(
        "classes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("board_code", board_type_enum, sa.ForeignKey("boards.code", ondelete="CASCADE"), nullable=False),
    )
    op.create_unique_constraint("uq_class_board", "classes", ["level", "board_code"])
    op.create_index("ix_classes_board_code", "classes", ["board_code"])

    # subjects table
    op.create_table(
        "subjects",
        sa.Column("code", sa.String(50), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("class_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False),
    )
    op.create_index("ix_subjects_class_id", "subjects", ["class_id"])

    # chapters table
    op.create_table(
        "chapters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("subject_code", sa.String(50), sa.ForeignKey("subjects.code", ondelete="CASCADE"), nullable=False),
        sa.Column("order_idx", sa.Integer(), default=0, nullable=False),
    )
    op.create_unique_constraint("uq_chapter_subject", "chapters", ["code", "subject_code"])
    op.create_index("ix_chapters_subject_code", "chapters", ["subject_code"])

    # topics table
    op.create_table(
        "topics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("chapter_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_idx", sa.Integer(), default=0, nullable=False),
    )
    op.create_unique_constraint("uq_topic_chapter", "topics", ["code", "chapter_id"])
    op.create_index("ix_topics_chapter_id", "topics", ["chapter_id"])

    # concepts table
    op.create_table(
        "concepts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("topics.id", ondelete="CASCADE"), nullable=False),
    )
    op.create_unique_constraint("uq_concept_topic", "concepts", ["code", "topic_id"])
    op.create_index("ix_concepts_topic_id", "concepts", ["topic_id"])

    # concept_prerequisites table
    op.create_table(
        "concept_prerequisites",
        sa.Column("concept_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("prerequisite_concept_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_concept_prereqs_prereq", "concept_prerequisites", ["prerequisite_concept_id"])

    # student_profiles table
    op.create_table(
        "student_profiles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("education_level", education_level_enum, nullable=False),
        sa.Column("board", board_type_enum, nullable=True),
        sa.Column("board_region", sa.String(100), nullable=True),
        sa.Column("preferred_language", sa.String(20), default="en", nullable=False),
        sa.Column("theme_preference", sa.String(20), default="system", nullable=False),
        sa.Column("onboarding_completed", sa.Boolean(), default=False, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # student_strong_subjects table
    op.create_table(
        "student_strong_subjects",
        sa.Column("student_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("subject_code", sa.String(50), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # student_weak_subjects table
    op.create_table(
        "student_weak_subjects",
        sa.Column("student_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("subject_code", sa.String(50), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # student_topic_progress table
    op.create_table(
        "student_topic_progress",
        sa.Column("student_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("topics.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("status", sa.String(50), default="not_started", nullable=False),
        sa.Column("progress_pct", sa.Integer(), default=0, nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_student_topic_progress_student", "student_topic_progress", ["student_profile_id"])

    # student_concept_mastery table
    op.create_table(
        "student_concept_mastery",
        sa.Column("student_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("concept_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("mastery_level", sa.Integer(), default=0, nullable=False),
        sa.Column("last_assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assessment_count", sa.Integer(), default=0, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_student_concept_mastery_student", "student_concept_mastery", ["student_profile_id"])

    # misconceptions table
    op.create_table(
        "misconceptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("student_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("concept_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_misconceptions_student", "misconceptions", ["student_profile_id"])
    op.create_index("ix_misconceptions_concept", "misconceptions", ["concept_id"])

    # learning_events table
    op.create_table(
        "learning_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_learning_events_user_type", "learning_events", ["user_id", "event_type"])
    op.create_index("ix_learning_events_created", "learning_events", ["created_at"])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index("ix_learning_events_created", table_name="learning_events")
    op.drop_index("ix_learning_events_user_type", table_name="learning_events")
    op.drop_table("learning_events")

    op.drop_index("ix_misconceptions_concept", table_name="misconceptions")
    op.drop_index("ix_misconceptions_student", table_name="misconceptions")
    op.drop_table("misconceptions")

    op.drop_index("ix_student_concept_mastery_student", table_name="student_concept_mastery")
    op.drop_table("student_concept_mastery")

    op.drop_index("ix_student_topic_progress_student", table_name="student_topic_progress")
    op.drop_table("student_topic_progress")

    op.drop_table("student_weak_subjects")
    op.drop_table("student_strong_subjects")
    op.drop_table("student_profiles")

    op.drop_index("ix_concept_prereqs_prereq", table_name="concept_prerequisites")
    op.drop_table("concept_prerequisites")

    op.drop_index("ix_concepts_topic_id", table_name="concepts")
    op.drop_constraint("uq_concept_topic", "concepts", type_="unique")
    op.drop_table("concepts")

    op.drop_index("ix_topics_chapter_id", table_name="topics")
    op.drop_constraint("uq_topic_chapter", "topics", type_="unique")
    op.drop_table("topics")

    op.drop_index("ix_chapters_subject_code", table_name="chapters")
    op.drop_constraint("uq_chapter_subject", "chapters", type_="unique")
    op.drop_table("chapters")

    op.drop_index("ix_subjects_class_id", table_name="subjects")
    op.drop_table("subjects")

    op.drop_constraint("uq_class_board", "classes", type_="unique")
    op.drop_index("ix_classes_board_code", table_name="classes")
    op.drop_table("classes")

    op.drop_index("ix_states_board_code", table_name="states")
    op.drop_table("states")

    op.drop_table("boards")
    op.drop_table("users")

    # Drop ENUM types
    board_type_enum = sa.Enum(name="board_type")
    board_type_enum.drop(op.get_bind(), checkfirst=True)

    education_level_enum = sa.Enum(name="education_level")
    education_level_enum.drop(op.get_bind(), checkfirst=True)