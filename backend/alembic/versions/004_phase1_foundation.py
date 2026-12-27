"""Phase 1 foundation: student_subjects, student_preferences, auth tokens, curriculum timestamps.

Additive, non-destructive migration preserving all existing data and history.

Revision ID: 004_phase1_foundation
Revises: 003_documents_and_rag
Create Date: 2026-12-28 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "004_phase1_foundation"
down_revision: Union[str, None] = "003_documents_and_rag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Persistent refresh tokens for revocation and rotation
    op.create_table(
        "refresh_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("jti_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_refresh_tokens_jti_hash", "refresh_tokens", ["jti_hash"], unique=True)
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    # 2. Hashed single-use password reset tokens
    op.create_table(
        "password_reset_tokens",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_password_reset_tokens_token_hash",
        "password_reset_tokens",
        ["token_hash"],
        unique=True,
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])

    # 3. Student enrolled subjects
    op.create_table(
        "student_subjects",
        sa.Column(
            "student_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "subject_code",
            sa.String(50),
            sa.ForeignKey("subjects.code", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_student_subjects_student", "student_subjects", ["student_profile_id"])

    # 4. Normalized student preferences
    op.create_table(
        "student_preferences",
        sa.Column(
            "student_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("preferred_language", sa.String(20), server_default="en", nullable=False),
        sa.Column("theme_preference", sa.String(20), server_default="system", nullable=False),
        sa.Column(
            "learning_objectives",
            postgresql.JSONB(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "teaching_style",
            postgresql.JSONB(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "available_learning_time",
            sa.String(50),
            server_default="30_minutes",
            nullable=False,
        ),
        sa.Column("custom_learning_time", sa.Integer(), nullable=True),
        sa.Column("desired_depth", sa.String(50), server_default="standard", nullable=False),
        sa.Column("existing_knowledge", sa.String(50), server_default="beginner", nullable=False),
        sa.Column("additional_context", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # 5. Additive columns on curriculum tables (state scoping, descriptions, sample marker, timestamps)
    for table in ("boards", "states", "classes", "subjects", "chapters", "topics", "concepts"):
        op.add_column(
            table,
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.add_column(
            table,
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )

    op.add_column(
        "subjects",
        sa.Column(
            "state_code",
            sa.String(50),
            sa.ForeignKey("states.code", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_subjects_state_code", "subjects", ["state_code"])
    op.add_column(
        "subjects",
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column("chapters", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "chapters",
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column("topics", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "topics",
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column(
        "concepts",
        sa.Column("order_idx", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "concepts",
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("concepts", "is_sample")
    op.drop_column("concepts", "order_idx")
    op.drop_column("topics", "is_sample")
    op.drop_column("topics", "description")
    op.drop_column("chapters", "is_sample")
    op.drop_column("chapters", "description")
    op.drop_column("subjects", "is_sample")
    op.drop_index("ix_subjects_state_code", table_name="subjects")
    op.drop_column("subjects", "state_code")

    for table in ("concepts", "topics", "chapters", "subjects", "classes", "states", "boards"):
        op.drop_column(table, "updated_at")
        op.drop_column(table, "created_at")

    op.drop_table("student_preferences")
    op.drop_index("ix_student_subjects_student", table_name="student_subjects")
    op.drop_table("student_subjects")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_token_hash", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_jti_hash", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
