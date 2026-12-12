"""Create optimization_sessions, optimization_recommendations, and resume_versions."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005_resume_optimization"
down_revision = "0004_job_analysis"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "optimization_sessions",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "analysis_id",
            Uuid,
            ForeignKey("public.analyses.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        Column("source_fingerprint", String(64), nullable=False),
        Column("baseline_document", JSONB, nullable=False),
        Column("current_document", JSONB, nullable=False),
        Column("schema_version", String(20), nullable=False),
        Column("generation_status", String(32), nullable=False),
        Column("review_status", String(32), nullable=False, server_default="in_review"),
        Column("provider", String(32), nullable=False),
        Column("model", String(128), nullable=False),
        Column("prompt_version", String(64), nullable=False),
        Column("baseline_score_snapshot", JSONB, nullable=False),
        Column("comparison_score_snapshot", JSONB, nullable=True),
        Column("revision", Integer, nullable=False, server_default="1"),
        Column("warnings", JSONB, nullable=False, server_default="[]"),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_optimization_sessions_user_created",
        "optimization_sessions",
        ["user_id", "created_at"],
        schema="public",
    )
    op.create_index(
        "ix_optimization_sessions_analysis",
        "optimization_sessions",
        ["analysis_id"],
        schema="public",
    )

    op.create_table(
        "optimization_recommendations",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "optimization_session_id",
            Uuid,
            ForeignKey("public.optimization_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("category", String(48), nullable=False),
        Column("priority", String(16), nullable=False),
        Column("target_section_id", String(64), nullable=False),
        Column("target_entry_id", String(64), nullable=True),
        Column("operation_type", String(32), nullable=False),
        Column("original_content", Text, nullable=True),
        Column("suggested_content", Text, nullable=False),
        Column("rationale", Text, nullable=False),
        Column("candidate_evidence_references", JSONB, nullable=False, server_default="[]"),
        Column("job_requirement_references", JSONB, nullable=False, server_default="[]"),
        Column("factual_claims", JSONB, nullable=False, server_default="[]"),
        Column("validation_status", String(32), nullable=False),
        Column("validation_warnings", JSONB, nullable=False, server_default="[]"),
        Column("review_status", String(16), nullable=False, server_default="pending"),
        Column("user_edited_content", Text, nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_opt_recs_session_created",
        "optimization_recommendations",
        ["optimization_session_id", "created_at"],
        schema="public",
    )

    op.create_table(
        "resume_versions",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "resume_id",
            Uuid,
            ForeignKey("public.resumes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "optimization_session_id",
            Uuid,
            ForeignKey("public.optimization_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column(
            "analysis_id",
            Uuid,
            ForeignKey("public.analyses.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column("version_name", String(160), nullable=False),
        Column("version_number", Integer, nullable=False),
        Column("document_data", JSONB, nullable=False),
        Column("schema_version", String(20), nullable=False),
        Column("score_snapshot", JSONB, nullable=True),
        Column("accepted_recommendation_ids", JSONB, nullable=False, server_default="[]"),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "version_name = btrim(version_name) AND char_length(version_name) BETWEEN 2 AND 160",
            name="resume_versions_name_check",
        ),
        schema="public",
    )
    op.create_index(
        "ix_resume_versions_user_created",
        "resume_versions",
        ["user_id", "created_at"],
        schema="public",
    )
    op.create_index(
        "ix_resume_versions_resume",
        "resume_versions",
        ["resume_id", "version_number"],
        schema="public",
    )

    op.execute("""
        CREATE OR REPLACE FUNCTION public.rolefit_touch_optimization_updated_at()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_optimization_updated_at() FROM PUBLIC")

    for table in ("optimization_sessions", "optimization_recommendations", "resume_versions"):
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
            "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_optimization_updated_at()"
        )


def downgrade() -> None:
    for table in ("resume_versions", "optimization_recommendations", "optimization_sessions"):
        op.execute(f"DROP TRIGGER rolefit_touch_{table} ON public.{table}")
    op.drop_index("ix_resume_versions_resume", table_name="resume_versions", schema="public")
    op.drop_index("ix_resume_versions_user_created", table_name="resume_versions", schema="public")
    op.drop_table("resume_versions", schema="public")
    op.drop_index(
        "ix_opt_recs_session_created",
        table_name="optimization_recommendations",
        schema="public",
    )
    op.drop_table("optimization_recommendations", schema="public")
    op.drop_index(
        "ix_optimization_sessions_analysis",
        table_name="optimization_sessions",
        schema="public",
    )
    op.drop_index(
        "ix_optimization_sessions_user_created",
        table_name="optimization_sessions",
        schema="public",
    )
    op.drop_table("optimization_sessions", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_optimization_updated_at()")
