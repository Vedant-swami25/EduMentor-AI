"""Phase 2: Teaching documents, 1024-dim pgvector chunks, lessons, and AI usage tracking.

Additive migration preserving all Phase 1 and legacy tables untouched.

Revision ID: 006_phase2_teaching_rag
Revises: 005_stored_files
Create Date: 2026-12-28 00:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
from pgvector.sqlalchemy import Vector
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "006_phase2_teaching_rag"
down_revision: Union[str, None] = "005_stored_files"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.create_table(
        "teaching_documents",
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
        sa.Column(
            "stored_file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("stored_files.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column("mime_type", sa.String(150), nullable=False),
        sa.Column("page_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(32), server_default="uploaded", nullable=False),
        sa.Column("ocr_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("ocr_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("extracted_artifact_key", sa.String(500), nullable=True),
        sa.Column(
            "structure_json",
            postgresql.JSONB(),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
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
    op.create_index("ix_teaching_documents_user_id", "teaching_documents", ["user_id"])
    op.create_index(
        "ix_teaching_documents_user_status", "teaching_documents", ["user_id", "status"]
    )
    op.create_index(
        "ix_teaching_documents_content_hash", "teaching_documents", ["user_id", "content_hash"]
    )

    op.create_table(
        "teaching_document_pages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teaching_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), server_default="", nullable=False),
        sa.Column("extraction_method", sa.String(40), server_default="local", nullable=False),
        sa.Column("needs_ocr", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "tables_json", postgresql.JSONB(), server_default=sa.text("'[]'"), nullable=False
        ),
        sa.Column(
            "figure_refs_json",
            postgresql.JSONB(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("document_id", "page_number", name="uq_teaching_doc_page"),
    )
    op.create_index("ix_teaching_doc_pages_doc_id", "teaching_document_pages", ["document_id"])

    op.create_table(
        "teaching_document_sections",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teaching_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "parent_section_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teaching_document_sections.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("level", sa.Integer(), server_default="1", nullable=False),
        sa.Column("section_type", sa.String(40), server_default="section", nullable=False),
        sa.Column("start_page", sa.Integer(), server_default="1", nullable=False),
        sa.Column("end_page", sa.Integer(), nullable=True),
        sa.Column("uncertain", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("order_idx", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_teaching_doc_sections_doc_id", "teaching_document_sections", ["document_id"]
    )

    op.create_table(
        "teaching_document_chunks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teaching_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "section_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teaching_document_sections.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column(
            "metadata_json", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False
        ),
        # 1024 dimensions matching mistral-embed
        sa.Column("embedding", Vector(1024), nullable=True),
        sa.Column("embedding_model", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_teaching_chunk_doc_idx"),
        sa.UniqueConstraint("document_id", "content_hash", name="uq_teaching_chunk_doc_hash"),
    )
    op.create_index("ix_teaching_chunks_user_id", "teaching_document_chunks", ["user_id"])
    op.create_index("ix_teaching_chunks_doc_id", "teaching_document_chunks", ["document_id"])
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_teaching_chunks_embedding_hnsw
        ON teaching_document_chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
        """
    )

    op.create_table(
        "teaching_lessons",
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
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("teaching_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("topic", sa.String(300), nullable=False),
        sa.Column("mode", sa.String(32), nullable=False),
        sa.Column("language", sa.String(20), server_default="en", nullable=False),
        sa.Column(
            "answer_source", sa.String(32), server_default="general_knowledge", nullable=False
        ),
        sa.Column("exam_details", sa.String(300), nullable=True),
        sa.Column("lesson_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "sources_json", postgresql.JSONB(), server_default=sa.text("'[]'"), nullable=False
        ),
        sa.Column(
            "providers_used_json",
            postgresql.JSONB(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column("grounded", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("completed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_teaching_lessons_user_id", "teaching_lessons", ["user_id"])
    op.create_index("ix_teaching_lessons_created_at", "teaching_lessons", ["created_at"])

    op.create_table(
        "ai_usage_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("task_type", sa.String(64), nullable=False),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("embedding_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ocr_pages", sa.Integer(), server_default="0", nullable=False),
        sa.Column("request_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("estimated_cost_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("status", sa.String(24), server_default="success", nullable=False),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_ai_usage_logs_created_at", "ai_usage_logs", ["created_at"])
    op.create_index(
        "ix_ai_usage_logs_provider_created", "ai_usage_logs", ["provider", "created_at"]
    )
    op.create_index("ix_ai_usage_logs_user_id", "ai_usage_logs", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_usage_logs_user_id", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_provider_created", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_created_at", table_name="ai_usage_logs")
    op.drop_table("ai_usage_logs")

    op.drop_index("ix_teaching_lessons_created_at", table_name="teaching_lessons")
    op.drop_index("ix_teaching_lessons_user_id", table_name="teaching_lessons")
    op.drop_table("teaching_lessons")

    op.execute("DROP INDEX IF EXISTS ix_teaching_chunks_embedding_hnsw;")
    op.drop_index("ix_teaching_chunks_doc_id", table_name="teaching_document_chunks")
    op.drop_index("ix_teaching_chunks_user_id", table_name="teaching_document_chunks")
    op.drop_table("teaching_document_chunks")

    op.drop_index("ix_teaching_doc_sections_doc_id", table_name="teaching_document_sections")
    op.drop_table("teaching_document_sections")

    op.drop_index("ix_teaching_doc_pages_doc_id", table_name="teaching_document_pages")
    op.drop_table("teaching_document_pages")

    op.drop_index("ix_teaching_documents_content_hash", table_name="teaching_documents")
    op.drop_index("ix_teaching_documents_user_status", table_name="teaching_documents")
    op.drop_index("ix_teaching_documents_user_id", table_name="teaching_documents")
    op.drop_table("teaching_documents")
