"""Phase 5 additive migration: concept_relationships, learning_roadmaps, roadmap_items."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "009_phase5_intel"
down_revision = "008_phase4_assessment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "concept_relationships",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("source_concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relation_type", sa.String(32), nullable=False, server_default="related"),
        sa.Column("weight", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_concept_id", "target_concept_id", "relation_type", name="uq_concept_rel_edge"),
    )
    op.create_index("ix_concept_rel_source", "concept_relationships", ["source_concept_id"])
    op.create_index("ix_concept_rel_target", "concept_relationships", ["target_concept_id"])

    op.create_table(
        "learning_roadmaps",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("available_minutes_per_day", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("time_scenario", sa.String(32), nullable=False, server_default="sufficient"),
        sa.Column("priority_mode", sa.String(64), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("recommended_next_json", json_type, nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_roadmaps_user_id", "learning_roadmaps", ["user_id"])

    op.create_table(
        "roadmap_items",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("roadmap_id", sa.Uuid(as_uuid=True), sa.ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("concept_label", sa.String(200), nullable=False),
        sa.Column("subject_code", sa.String(64), nullable=True),
        sa.Column("chapter_name", sa.String(200), nullable=True),
        sa.Column("topic_name", sa.String(200), nullable=True),
        sa.Column("category", sa.String(32), nullable=False, server_default="upcoming"),
        sa.Column("learning_status", sa.String(32), nullable=False, server_default="not_started"),
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("locked_by_prerequisites_json", json_type, nullable=False),
        sa.Column("postponed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("order_idx", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_roadmap_items_roadmap_id", "roadmap_items", ["roadmap_id"])
    op.create_index("ix_roadmap_items_user_id", "roadmap_items", ["user_id"])


def downgrade() -> None:
    op.drop_table("roadmap_items")
    op.drop_table("learning_roadmaps")
    op.drop_table("concept_relationships")
