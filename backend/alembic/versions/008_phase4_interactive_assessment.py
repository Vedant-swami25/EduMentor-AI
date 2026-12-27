"""Phase 4 additive migration: interactive checkpoints, student responses,
evaluations, misconception records, recovery sessions/attempts, assessments,
submissions, results, and concept performance events.

Reuses existing student_topic_progress, student_concept_mastery, misconceptions,
and learning_events tables without dropping or modifying any data.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "008_phase4_assessment"
down_revision = "007_phase3_media_pipeline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "learning_checkpoints",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("lesson_id", sa.Uuid(as_uuid=True), sa.ForeignKey("teaching_lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("segment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("lesson_segments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_idx", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("timestamp_sec", sa.Float(), nullable=True),
        sa.Column("concept_label", sa.String(200), nullable=False, server_default="General"),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("question_type", sa.String(40), nullable=False, server_default="mcq"),
        sa.Column("options_json", json_type, nullable=False),
        sa.Column("expected_answer", sa.Text(), nullable=False),
        sa.Column("evaluation_criteria", sa.Text(), nullable=False, server_default=""),
        sa.Column("tolerance", sa.Float(), nullable=False, server_default="0.02"),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("max_marks", sa.Float(), nullable=False, server_default="1"),
        sa.Column("required", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_checkpoints_lesson_id", "learning_checkpoints", ["lesson_id"])
    op.create_index("ix_learning_checkpoints_user_id", "learning_checkpoints", ["user_id"])

    op.create_table(
        "student_responses",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("checkpoint_id", sa.Uuid(as_uuid=True), sa.ForeignKey("learning_checkpoints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("language", sa.String(20), nullable=False, server_default="en"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_student_responses_checkpoint_user", "student_responses", ["checkpoint_id", "user_id"])
    op.create_index("ix_student_responses_user_id", "student_responses", ["user_id"])

    op.create_table(
        "answer_evaluations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("response_id", sa.Uuid(as_uuid=True), sa.ForeignKey("student_responses.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("checkpoint_id", sa.Uuid(as_uuid=True), sa.ForeignKey("learning_checkpoints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("max_score", sa.Float(), nullable=False),
        sa.Column("correctness_status", sa.String(24), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=False),
        sa.Column("correct_explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("missing_concepts_json", json_type, nullable=False),
        sa.Column("error_category", sa.String(64), nullable=True),
        sa.Column("suggested_next_action", sa.String(64), nullable=False, server_default="continue"),
        sa.Column("evaluation_method", sa.String(40), nullable=False, server_default="deterministic"),
        sa.Column("rubric_json", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_answer_evaluations_user_id", "answer_evaluations", ["user_id"])

    op.create_table(
        "misconception_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evaluation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("answer_evaluations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("concept_label", sa.String(200), nullable=False),
        sa.Column("student_answer", sa.Text(), nullable=False),
        sa.Column("expected_answer", sa.Text(), nullable=False),
        sa.Column("error_category", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("confidence_level", sa.String(16), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("clarifying_question", sa.Text(), nullable=True),
        sa.Column("recommended_strategy", sa.String(64), nullable=False, server_default="simpler_explanation"),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_misconception_records_user_id", "misconception_records", ["user_id"])
    op.create_index("ix_misconception_records_concept", "misconception_records", ["user_id", "concept_label"])

    op.create_table(
        "recovery_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("checkpoint_id", sa.Uuid(as_uuid=True), sa.ForeignKey("learning_checkpoints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("concept_label", sa.String(200), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("strategies_used_json", json_type, nullable=False),
        sa.Column("prerequisite_recommendation", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recovery_sessions_user_id", "recovery_sessions", ["user_id"])
    op.create_index("ix_recovery_sessions_checkpoint", "recovery_sessions", ["checkpoint_id", "user_id"])

    op.create_table(
        "recovery_attempts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), sa.ForeignKey("recovery_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("strategy", sa.String(64), nullable=False),
        sa.Column("alternative_explanation", sa.Text(), nullable=False),
        sa.Column("recovery_question", sa.Text(), nullable=False),
        sa.Column("expected_answer", sa.Text(), nullable=False),
        sa.Column("student_answer", sa.Text(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("correctness_status", sa.String(24), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "attempt_number", name="uq_recovery_attempt_num"),
    )
    op.create_index("ix_recovery_attempts_session_id", "recovery_attempts", ["session_id"])

    op.create_table(
        "assessments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lesson_id", sa.Uuid(as_uuid=True), sa.ForeignKey("teaching_lessons.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subject_code", sa.String(64), nullable=True),
        sa.Column("topic", sa.String(300), nullable=False),
        sa.Column("assessment_type", sa.String(40), nullable=False, server_default="topic"),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("learning_mode", sa.String(32), nullable=False, server_default="basic_overview"),
        sa.Column("language", sa.String(20), nullable=False, server_default="en"),
        sa.Column("total_marks", sa.Float(), nullable=False, server_default="0"),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
        sa.Column("unlocked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("unlock_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(24), nullable=False, server_default="locked"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assessments_user_id", "assessments", ["user_id"])
    op.create_index("ix_assessments_lesson_id", "assessments", ["lesson_id"])

    op.create_table(
        "assessment_questions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("assessment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("order_idx", sa.Integer(), nullable=False),
        sa.Column("concept_label", sa.String(200), nullable=False, server_default="General"),
        sa.Column("question_type", sa.String(40), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("options_json", json_type, nullable=False),
        sa.Column("expected_answer", sa.Text(), nullable=False),
        sa.Column("rubric", sa.Text(), nullable=False, server_default=""),
        sa.Column("tolerance", sa.Float(), nullable=False, server_default="0.02"),
        sa.Column("marks", sa.Float(), nullable=False, server_default="1"),
        sa.UniqueConstraint("assessment_id", "order_idx", name="uq_assessment_question_idx"),
    )
    op.create_index("ix_assessment_questions_assessment_id", "assessment_questions", ["assessment_id"])

    op.create_table(
        "assessment_submissions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("assessment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("answers_json", json_type, nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("assessment_id", "user_id", "idempotency_key", name="uq_assessment_sub_idem"),
    )
    op.create_index("ix_assessment_submissions_user_id", "assessment_submissions", ["user_id"])

    op.create_table(
        "assessment_results",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("submission_id", sa.Uuid(as_uuid=True), sa.ForeignKey("assessment_submissions.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("assessment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("total_score", sa.Float(), nullable=False),
        sa.Column("max_score", sa.Float(), nullable=False),
        sa.Column("percentage", sa.Float(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("partial_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("incorrect_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("concept_breakdown_json", json_type, nullable=False),
        sa.Column("strong_concepts_json", json_type, nullable=False),
        sa.Column("weak_concepts_json", json_type, nullable=False),
        sa.Column("recommendations_json", json_type, nullable=False),
        sa.Column("question_reviews_json", json_type, nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assessment_results_user_id", "assessment_results", ["user_id"])
    op.create_index("ix_assessment_results_assessment_id", "assessment_results", ["assessment_id"])

    op.create_table(
        "concept_performance_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("concept_id", sa.Uuid(as_uuid=True), sa.ForeignKey("concepts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("concept_label", sa.String(200), nullable=False),
        sa.Column("subject_code", sa.String(64), nullable=True),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("max_score", sa.Float(), nullable=False),
        sa.Column("correctness_status", sa.String(24), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("duration_sec", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata_json", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_concept_perf_user_label", "concept_performance_events", ["user_id", "concept_label"])
    op.create_index("ix_concept_perf_created_at", "concept_performance_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("concept_performance_events")
    op.drop_table("assessment_results")
    op.drop_table("assessment_submissions")
    op.drop_table("assessment_questions")
    op.drop_table("assessments")
    op.drop_table("recovery_attempts")
    op.drop_table("recovery_sessions")
    op.drop_table("misconception_records")
    op.drop_table("answer_evaluations")
    op.drop_table("student_responses")
    op.drop_table("learning_checkpoints")
