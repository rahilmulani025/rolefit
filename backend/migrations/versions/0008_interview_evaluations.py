"""Create interview_evaluation_runs, answer_evaluations, and performance_reports with forced RLS."""

from alembic import op
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008_interview_evaluations"
down_revision = "0007_interview_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview_evaluation_runs",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "session_id",
            Uuid,
            ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("evaluation_version", Integer, nullable=False, server_default="1"),
        Column("source_fingerprint", String(64), nullable=False),
        Column("rubric_version", String(20), nullable=False),
        Column("scoring_methodology_version", String(40), nullable=False),
        Column("prompt_version", String(64), nullable=False),
        Column("provider", String(32), nullable=False),
        Column("model", String(128), nullable=False),
        Column("status", String(32), nullable=False, server_default="queued"),
        Column("total_eligible_answers", Integer, nullable=False, server_default="0"),
        Column("evaluated_answer_count", Integer, nullable=False, server_default="0"),
        Column("failed_answer_count", Integer, nullable=False, server_default="0"),
        Column("revision", Integer, nullable=False, server_default="1"),
        Column("started_at", DateTime(timezone=True), nullable=True),
        Column("completed_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_eval_runs_user_session",
        "interview_evaluation_runs",
        ["user_id", "session_id", "created_at"],
        schema="public",
    )

    op.create_table(
        "answer_evaluations",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "evaluation_run_id",
            Uuid,
            ForeignKey("public.interview_evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        Column(
            "answer_id",
            Uuid,
            ForeignKey("public.interview_answers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column("rubric_id", String(48), nullable=False),
        Column("rubric_version", String(20), nullable=False),
        Column("criterion_assessments", JSONB, nullable=False, server_default="[]"),
        Column("concept_assessments", JSONB, nullable=False, server_default="[]"),
        Column("evidence_references", JSONB, nullable=False, server_default="[]"),
        Column("strengths", JSONB, nullable=False, server_default="[]"),
        Column("improvement_areas", JSONB, nullable=False, server_default="[]"),
        Column("feedback", Text, nullable=False, server_default=""),
        Column("suggested_answer", Text, nullable=False, server_default=""),
        Column("study_topics", JSONB, nullable=False, server_default="[]"),
        Column("assessment_limitations", JSONB, nullable=False, server_default="[]"),
        Column("weighted_score", Float, nullable=True),
        Column("status", String(24), nullable=False, server_default="completed"),
        Column("error_message", Text, nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("evaluation_run_id", "question_id", name="uq_answer_evals_run_question"),
        schema="public",
    )
    op.create_index(
        "ix_answer_evals_run",
        "answer_evaluations",
        ["evaluation_run_id"],
        schema="public",
    )

    op.create_table(
        "performance_reports",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "session_id",
            Uuid,
            ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "evaluation_run_id",
            Uuid,
            ForeignKey("public.interview_evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("report_version", Integer, nullable=False, server_default="1"),
        Column("scoring_methodology_version", String(40), nullable=False),
        Column("primary_answer_quality", Float, nullable=True),
        Column("primary_answer_coverage", Float, nullable=False, server_default="0"),
        Column("primary_coverage_adjusted_score", Float, nullable=True),
        Column("followup_answer_quality", Float, nullable=True),
        Column("category_scores", JSONB, nullable=False, server_default="[]"),
        Column("completion_statistics", JSONB, nullable=False, server_default="{}"),
        Column("evaluation_coverage", JSONB, nullable=False, server_default="{}"),
        Column("strengths", JSONB, nullable=False, server_default="[]"),
        Column("improvement_areas", JSONB, nullable=False, server_default="[]"),
        Column("preparation_plan", JSONB, nullable=False, server_default="[]"),
        Column("assessment_limitations", JSONB, nullable=False, server_default="[]"),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("evaluation_run_id", name="uq_perf_reports_run"),
        schema="public",
    )
    op.create_index(
        "ix_perf_reports_user_created",
        "performance_reports",
        ["user_id", "created_at"],
        schema="public",
    )

    op.execute("""
        CREATE OR REPLACE FUNCTION public.rolefit_touch_evaluation_updated_at()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_evaluation_updated_at() FROM PUBLIC")

    for table in ("interview_evaluation_runs", "answer_evaluations", "performance_reports"):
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

    for table in ("interview_evaluation_runs", "answer_evaluations"):
        op.execute(
            f"CREATE TRIGGER rolefit_touch_{table} "
            f"BEFORE UPDATE ON public.{table} "
            "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_evaluation_updated_at()"
        )


def downgrade() -> None:
    for table in ("answer_evaluations", "interview_evaluation_runs"):
        op.execute(f"DROP TRIGGER rolefit_touch_{table} ON public.{table}")
    op.drop_index("ix_perf_reports_user_created", table_name="performance_reports", schema="public")
    op.drop_table("performance_reports", schema="public")
    op.drop_index("ix_answer_evals_run", table_name="answer_evaluations", schema="public")
    op.drop_table("answer_evaluations", schema="public")
    op.drop_index(
        "ix_eval_runs_user_session", table_name="interview_evaluation_runs", schema="public"
    )
    op.drop_table("interview_evaluation_runs", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_evaluation_updated_at()")
