"""Add answer input provenance and interview_adaptive_decisions with forced RLS."""

from alembic import op
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009_voice_adaptive_interviews"
down_revision = "0008_interview_evaluations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "interview_answers",
        Column("input_mode", String(32), nullable=False, server_default="typed"),
        schema="public",
    )
    op.add_column(
        "interview_answers",
        Column(
            "input_metadata",
            JSONB,
            nullable=False,
            server_default=text("'{}'::jsonb"),
        ),
        schema="public",
    )

    op.create_table(
        "interview_adaptive_decisions",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "session_id",
            Uuid,
            ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "triggering_answer_id",
            Uuid,
            ForeignKey("public.interview_answers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("policy_version", String(40), nullable=False),
        Column(
            "recent_assessment_refs",
            JSONB,
            nullable=False,
            server_default=text("'[]'::jsonb"),
        ),
        Column("recent_average_score", Float, nullable=True),
        Column("previous_difficulty", String(24), nullable=False),
        Column("new_difficulty", String(24), nullable=False),
        Column("reason_code", String(48), nullable=False),
        Column(
            "affected_question_id",
            Uuid,
            ForeignKey("public.interview_questions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column("application_status", String(32), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint(
            "session_id",
            "triggering_answer_id",
            name="uq_adaptive_decisions_session_trigger",
        ),
        schema="public",
    )
    op.create_index(
        "ix_adaptive_decisions_session",
        "interview_adaptive_decisions",
        ["session_id", "created_at"],
        schema="public",
    )

    op.execute("ALTER TABLE public.interview_adaptive_decisions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.interview_adaptive_decisions FORCE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON public.interview_adaptive_decisions "
        "FROM PUBLIC, anon, authenticated, service_role"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE "
        "ON public.interview_adaptive_decisions TO rolefit_runtime"
    )
    op.execute(
        "CREATE POLICY rolefit_interview_adaptive_decisions_select "
        "ON public.interview_adaptive_decisions FOR SELECT "
        "USING ((SELECT auth.uid()) = user_id)"
    )
    op.execute(
        "CREATE POLICY rolefit_interview_adaptive_decisions_insert "
        "ON public.interview_adaptive_decisions FOR INSERT "
        "WITH CHECK ((SELECT auth.uid()) = user_id)"
    )
    op.execute(
        "CREATE POLICY rolefit_interview_adaptive_decisions_update "
        "ON public.interview_adaptive_decisions FOR UPDATE "
        "USING ((SELECT auth.uid()) = user_id) WITH CHECK ((SELECT auth.uid()) = user_id)"
    )
    op.execute(
        "CREATE POLICY rolefit_interview_adaptive_decisions_delete "
        "ON public.interview_adaptive_decisions FOR DELETE "
        "USING ((SELECT auth.uid()) = user_id)"
    )


def downgrade() -> None:
    op.drop_index(
        "ix_adaptive_decisions_session",
        table_name="interview_adaptive_decisions",
        schema="public",
    )
    op.drop_table("interview_adaptive_decisions", schema="public")
    op.drop_column("interview_answers", "input_metadata", schema="public")
    op.drop_column("interview_answers", "input_mode", schema="public")
