"""Create stored_files metadata table for centralized StorageService.

Stores metadata and relative POSIX storage keys only (never binaries or drive paths).

Revision ID: 005_stored_files
Revises: 004_phase1_foundation
Create Date: 2026-12-28 00:15:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "005_stored_files"
down_revision: Union[str, None] = "004_phase1_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "stored_files",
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
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("stored_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False, unique=True),
        sa.Column("file_category", sa.String(100), nullable=False),
        sa.Column("mime_type", sa.String(150), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("storage_backend", sa.String(30), server_default="local", nullable=False),
        sa.Column("processing_status", sa.String(30), server_default="uploaded", nullable=False),
        sa.Column("availability_status", sa.String(30), server_default="available", nullable=False),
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
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_stored_files_user_id", "stored_files", ["user_id"])
    op.create_index(
        "ix_stored_files_user_status", "stored_files", ["user_id", "availability_status"]
    )
    op.create_index("ix_stored_files_category", "stored_files", ["file_category"])
    op.create_index("ix_stored_files_storage_key", "stored_files", ["storage_key"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_stored_files_storage_key", table_name="stored_files")
    op.drop_index("ix_stored_files_category", table_name="stored_files")
    op.drop_index("ix_stored_files_user_status", table_name="stored_files")
    op.drop_index("ix_stored_files_user_id", table_name="stored_files")
    op.drop_table("stored_files")
