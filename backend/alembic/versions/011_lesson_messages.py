"""Additive migration 011: lesson_messages for persistent follow-up teaching chat."""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "011_lesson_messages"
down_revision = "010_textbook_library"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "lesson_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "lesson_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("teaching_lessons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("intent", sa.String(40), nullable=False, server_default="doubt"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources_json", json_type, nullable=False),
        sa.Column("grounded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lesson_messages_lesson_id", "lesson_messages", ["lesson_id"])
    op.create_index("ix_lesson_messages_user_id", "lesson_messages", ["user_id"])
    op.create_index("ix_lesson_messages_created_at", "lesson_messages", ["created_at"])


def downgrade() -> None:
    op.drop_table("lesson_messages")
