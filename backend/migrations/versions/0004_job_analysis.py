"""Create target_jobs, job_requirements, and analyses with forced RLS."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004_job_analysis"
down_revision = "0003_candidate_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "target_jobs",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column("role_title", String(200), nullable=False),
        Column("company_name", String(200), nullable=True),
        Column("location", String(200), nullable=True),
        Column("job_description", Text, nullable=False),
        Column("description_checksum", String(64), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "role_title = btrim(role_title) AND char_length(role_title) BETWEEN 2 AND 200",
            name="target_jobs_role_title_check",
        ),
        schema="public",
    )
    op.create_index(
        "ix_target_jobs_user_checksum",
        "target_jobs",
        ["user_id", "description_checksum"],
        schema="public",
    )

    op.create_table(
        "job_requirements",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "target_job_id",
            Uuid,
            ForeignKey("public.target_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("schema_version", String(20), nullable=False),
        Column("requirements_data", JSONB, nullable=False),
        Column("provider", String(32), nullable=False),
        Column("model", String(100), nullable=False),
        Column("prompt_version", String(64), nullable=False),
        Column("source_checksum", String(64), nullable=False),
        Column("warnings", JSONB, nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_job_requirements_user_job",
        "job_requirements",
        ["user_id", "target_job_id"],
        schema="public",
    )

    op.create_table(
        "analyses",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "resume_id",
            Uuid,
            ForeignKey("public.resumes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "candidate_profile_id",
            Uuid,
            ForeignKey("public.candidate_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "target_job_id",
            Uuid,
            ForeignKey("public.target_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "job_requirements_id",
            Uuid,
            ForeignKey("public.job_requirements.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("candidate_profile_snapshot", JSONB, nullable=False),
        Column("source_fingerprint", String(64), nullable=False),
        Column("analysis_status", String(32), nullable=False),
        Column("matching_version", String(64), nullable=False),
        Column("scoring_version", String(64), nullable=False),
        Column("component_scores", JSONB, nullable=False),
        Column("default_weights", JSONB, nullable=False),
        Column("effective_weights", JSONB, nullable=False),
        Column("overall_score", Float, nullable=True),
        Column("interpretation", String(40), nullable=False),
        Column("assessment_coverage", JSONB, nullable=False),
        Column("match_results", JSONB, nullable=False),
        Column("gap_analysis", JSONB, nullable=False),
        Column("improvement_opportunities", JSONB, nullable=False),
        Column("warnings", JSONB, nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "analysis_status IN ('completed', 'completed_with_warnings', 'failed')",
            name="analyses_status_check",
        ),
        schema="public",
    )
    op.create_index(
        "ix_analyses_user_created_at",
        "analyses",
        ["user_id", "created_at"],
        schema="public",
    )

    op.execute("""
        CREATE FUNCTION public.rolefit_touch_analysis_updated_at() RETURNS trigger
        LANGUAGE plpgsql SET search_path = '' AS $$
        BEGIN
            NEW.updated_at := statement_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_analysis_updated_at() FROM PUBLIC")

    for table in ("target_jobs", "job_requirements", "analyses"):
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
        op.execute(
            f"CREATE TRIGGER rolefit_touch_{table} "
            f"BEFORE UPDATE ON public.{table} "
            "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_analysis_updated_at()"
        )


def downgrade() -> None:
    for table in ("analyses", "job_requirements", "target_jobs"):
        op.execute(f"DROP TRIGGER rolefit_touch_{table} ON public.{table}")
    op.drop_index("ix_analyses_user_created_at", table_name="analyses", schema="public")
    op.drop_table("analyses", schema="public")
    op.drop_index("ix_job_requirements_user_job", table_name="job_requirements", schema="public")
    op.drop_table("job_requirements", schema="public")
    op.drop_index("ix_target_jobs_user_checksum", table_name="target_jobs", schema="public")
    op.drop_table("target_jobs", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_analysis_updated_at()")
