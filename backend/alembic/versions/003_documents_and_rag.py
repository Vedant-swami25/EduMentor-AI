"""Documents and RAG tables for Phase 2

Revision ID: 003_documents_and_rag
Revises: 002_seed_data
Create Date: 2024-01-01 00:00:02.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "003_documents_and_rag"
down_revision: Union[str, None] = "002_seed_data"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create pgvector extension if not exists
    op.execute('CREATE EXTENSION IF NOT EXISTS vector;')

    # Create ENUM types idempotently, then pass create_type=False to create_table
    processing_status_enum = postgresql.ENUM(
        "queued", "processing", "completed", "failed",
        name="processing_status",
        create_type=False,
    )
    processing_status_enum.create(op.get_bind(), checkfirst=True)

    processing_stage_enum = postgresql.ENUM(
        "extract", "ocr", "structure", "chunk", "embed", "complete",
        name="processing_stage",
        create_type=False,
    )
    processing_stage_enum.create(op.get_bind(), checkfirst=True)

    job_status_enum = postgresql.ENUM(
        "pending", "running", "completed", "failed",
        name="job_status",
        create_type=False,
    )
    job_status_enum.create(op.get_bind(), checkfirst=True)

    # documents table
    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("processing_status", processing_status_enum, default="queued", nullable=False, index=True),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("extracted_text_available", sa.Boolean(), default=False, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_documents_user_id", "documents", ["user_id"])

    # document_pages table
    op.create_table(
        "document_pages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("ocr_applied", sa.Boolean(), default=False, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_unique_constraint("uq_document_page", "document_pages", ["document_id", "page_number"])

    # document_sections table
    op.create_table(
        "document_sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("parent_section_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("document_sections.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("start_page", sa.Integer(), nullable=False),
        sa.Column("end_page", sa.Integer(), nullable=True),
        sa.Column("order_idx", sa.Integer(), default=0, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_document_sections_document_id", "document_sections", ["document_id"])
    op.create_index("ix_document_sections_parent", "document_sections", ["parent_section_id"])

    # document_chunks table (with pgvector embedding)
    op.create_table(
        "document_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("document_sections.id", ondelete="SET NULL"), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(1536), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    op.create_index("ix_document_chunks_section_id", "document_chunks", ["section_id"])

    # Vector similarity search index (HNSW)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw
        ON document_chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
    """)

    # document_processing_jobs table
    op.create_table(
        "document_processing_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage", processing_stage_enum, nullable=False),
        sa.Column("status", job_status_enum, default="pending", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_processing_jobs_document_id", "document_processing_jobs", ["document_id"])
    op.create_index("ix_processing_jobs_status", "document_processing_jobs", ["status"])


def downgrade() -> None:
    # Drop indexes
    op.drop_index("ix_processing_jobs_status", table_name="document_processing_jobs")
    op.drop_index("ix_processing_jobs_document_id", table_name="document_processing_jobs")
    op.drop_index("ix_document_chunks_section_id", table_name="document_chunks")
    op.drop_index("ix_document_chunks_document_id", table_name="document_chunks")
    op.drop_index("ix_document_sections_parent", table_name="document_sections")
    op.drop_index("ix_document_sections_document_id", table_name="document_sections")
    op.drop_constraint("uq_document_page", "document_pages", type_="unique")
    op.drop_index("ix_documents_user_id", table_name="documents")

    # Drop tables
    op.drop_table("document_processing_jobs")
    op.drop_table("document_chunks")
    op.drop_table("document_sections")
    op.drop_table("document_pages")
    op.drop_table("documents")

    # Drop ENUM types
    job_status_enum = sa.Enum(name="job_status")
    job_status_enum.drop(op.get_bind(), checkfirst=True)

    processing_stage_enum = sa.Enum(name="processing_stage")
    processing_stage_enum.drop(op.get_bind(), checkfirst=True)

    processing_status_enum = sa.Enum(name="processing_status")
    processing_status_enum.drop(op.get_bind(), checkfirst=True)

    # Drop pgvector extension (only if no other tables use it)
    # op.execute('DROP EXTENSION IF EXISTS vector;')