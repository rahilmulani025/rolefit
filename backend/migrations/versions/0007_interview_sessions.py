"""Create interview_sessions, interview_questions, and interview_answers with forced RLS."""

from alembic import op
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007_interview_sessions"
down_revision = "0006_resume_exports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview_sessions",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "candidate_profile_id",
            Uuid,
            ForeignKey("public.candidate_profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column(
            "analysis_id",
            Uuid,
            ForeignKey("public.analyses.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column(
            "resume_version_id",
            Uuid,
            ForeignKey("public.resume_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column("context_type", String(32), nullable=False),
        Column("context_snapshot", JSONB, nullable=False),
        Column("source_fingerprint", String(64), nullable=False),
        Column("target_role", String(200), nullable=False),
        Column("company", String(200), nullable=True),
        Column("configuration", JSONB, nullable=False),
        Column("status", String(32), nullable=False, server_default="ready"),
        Column("generation_status", String(32), nullable=False, server_default="completed"),
        Column("current_question_id", Uuid, nullable=True),
        Column("primary_question_count", Integer, nullable=False),
        Column("followup_count", Integer, nullable=False, server_default="0"),
        Column("answered_count", Integer, nullable=False, server_default="0"),
        Column("skipped_count", Integer, nullable=False, server_default="0"),
        Column("provider", String(32), nullable=True),
        Column("model", String(128), nullable=True),
        Column("prompt_version", String(64), nullable=True),
        Column("warnings", JSONB, nullable=False, server_default="[]"),
        Column("revision", Integer, nullable=False, server_default="1"),
        Column("started_at", DateTime(timezone=True), nullable=True),
        Column("paused_at", DateTime(timezone=True), nullable=True),
        Column("resumed_at", DateTime(timezone=True), nullable=True),
        Column("completed_at", DateTime(timezone=True), nullable=True),
        Column("active_duration_seconds", Integer, nullable=False, server_default="0"),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_interview_sessions_user_created",
        "interview_sessions",
        ["user_id", "created_at"],
        schema="public",
    )
    op.create_index(
        "ix_interview_sessions_user_status",
        "interview_sessions",
        ["user_id", "status"],
        schema="public",
    )

    op.create_table(
        "interview_questions",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "session_id",
            Uuid,
            ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("sequence_number", Integer, nullable=False),
        Column("question_text", Text, nullable=False),
        Column("category", String(32), nullable=False),
        Column("difficulty", String(24), nullable=False),
        Column("topic", String(120), nullable=False),
        Column("source_references", JSONB, nullable=False, server_default="{}"),
        Column("expected_concepts", JSONB, nullable=False, server_default="[]"),
        Column("evaluation_criteria", JSONB, nullable=False, server_default="[]"),
        Column(
            "parent_question_id",
            Uuid,
            ForeignKey("public.interview_questions.id", ondelete="CASCADE"),
            nullable=True,
        ),
        Column("is_followup", Boolean, nullable=False, server_default="false"),
        Column("generation_metadata", JSONB, nullable=False, server_default="{}"),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_interview_questions_session_seq",
        "interview_questions",
        ["session_id", "sequence_number"],
        schema="public",
    )

    op.create_table(
        "interview_answers",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "session_id",
            Uuid,
            ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "question_id",
            Uuid,
            ForeignKey("public.interview_questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("answer_text", Text, nullable=False, server_default=""),
        Column("answer_status", String(24), nullable=False, server_default="unanswered"),
        Column("revision", Integer, nullable=False, server_default="1"),
        Column("first_saved_at", DateTime(timezone=True), nullable=True),
        Column("submitted_at", DateTime(timezone=True), nullable=True),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("session_id", "question_id", name="uq_interview_answers_session_question"),
        schema="public",
    )
    op.create_index(
        "ix_interview_answers_session",
        "interview_answers",
        ["session_id"],
        schema="public",
    )

    op.execute("""
        CREATE OR REPLACE FUNCTION public.rolefit_touch_interview_updated_at()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_interview_updated_at() FROM PUBLIC")

    for table in ("interview_sessions", "interview_questions", "interview_answers"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated, service_role")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON public.{table} TO rolefit_runtime")
        op.execute(
            f"CREATE POLICY rolefit_{table}_select ON public.{table} FOR SELECT "
            "USING ((SELECT auth.uid()) = user_id)"
        )
        op.execute(
            f"CREATE POLICY rolefit_{table}_insert ON public.{table} FOR INSERT "
            "WITH CHECK ((SELECT auth.uid()) = user_id)"
        )
        op.execute(
            f"CREATE POLICY rolefit_{table}_update ON public.{table} FOR UPDATE "
            "USING ((SELECT auth.uid()) = user_id) WITH CHECK ((SELECT auth.uid()) = user_id)"
        )
        op.execute(
            f"CREATE POLICY rolefit_{table}_delete ON public.{table} FOR DELETE "
            "USING ((SELECT auth.uid()) = user_id)"
        )

    for table in ("interview_sessions", "interview_answers"):
        op.execute(
            f"CREATE TRIGGER rolefit_touch_{table} "
            f"BEFORE UPDATE ON public.{table} "
            "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_interview_updated_at()"
        )


def downgrade() -> None:
    for table in ("interview_answers", "interview_sessions"):
        op.execute(f"DROP TRIGGER rolefit_touch_{table} ON public.{table}")
    op.drop_index("ix_interview_answers_session", table_name="interview_answers", schema="public")
    op.drop_table("interview_answers", schema="public")
    op.drop_index(
        "ix_interview_questions_session_seq",
        table_name="interview_questions",
        schema="public",
    )
    op.drop_table("interview_questions", schema="public")
    op.drop_index(
        "ix_interview_sessions_user_status",
        table_name="interview_sessions",
        schema="public",
    )
    op.drop_index(
        "ix_interview_sessions_user_created",
        table_name="interview_sessions",
        schema="public",
    )
    op.drop_table("interview_sessions", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_interview_updated_at()")
