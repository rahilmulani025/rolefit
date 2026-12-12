"""Create candidate_profiles and ai_usage_logs with forced RLS."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003_candidate_profiles"
down_revision = "0002_resumes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "candidate_profiles",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "resume_id",
            Uuid,
            ForeignKey("public.resumes.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        Column("schema_version", String(20), nullable=False),
        Column("profile_data", JSONB, nullable=False),
        Column("original_ai_profile_data", JSONB, nullable=False),
        Column("pending_ai_profile_data", JSONB, nullable=True),
        Column("review_status", String(32), nullable=False),
        Column("generation_status", String(32), nullable=False),
        Column("provider", String(32), nullable=False),
        Column("model", String(100), nullable=False),
        Column("prompt_version", String(64), nullable=False),
        Column("source_checksum", String(64), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("confirmed_at", DateTime(timezone=True), nullable=True),
        CheckConstraint(
            "review_status IN ('needs_review', 'corrected', 'confirmed')",
            name="candidate_profiles_review_status_check",
        ),
        CheckConstraint(
            "generation_status IN ('completed', 'completed_with_warnings', 'failed')",
            name="candidate_profiles_generation_status_check",
        ),
        schema="public",
    )
    op.create_index(
        "ix_candidate_profiles_user_id",
        "candidate_profiles",
        ["user_id"],
        schema="public",
    )

    op.create_table(
        "ai_usage_logs",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column("operation_type", String(64), nullable=False),
        Column("provider", String(32), nullable=False),
        Column("model", String(100), nullable=False),
        Column("prompt_version", String(64), nullable=False),
        Column("request_status", String(32), nullable=False),
        Column("input_tokens", Integer, nullable=True),
        Column("output_tokens", Integer, nullable=True),
        Column("latency_ms", Integer, nullable=False),
        Column("retry_count", Integer, nullable=False),
        Column("error_category", String(64), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "request_status IN ('succeeded', 'failed')",
            name="ai_usage_logs_request_status_check",
        ),
        schema="public",
    )
    op.create_index(
        "ix_ai_usage_logs_user_created_at",
        "ai_usage_logs",
        ["user_id", "created_at"],
        schema="public",
    )

    for table in ("candidate_profiles",):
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

    op.execute("ALTER TABLE public.ai_usage_logs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.ai_usage_logs FORCE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.ai_usage_logs FROM PUBLIC, anon, authenticated, service_role")
    op.execute("GRANT SELECT, INSERT ON public.ai_usage_logs TO rolefit_runtime")
    op.execute(
        "CREATE POLICY rolefit_ai_usage_logs_select ON public.ai_usage_logs FOR SELECT "
        "USING ((SELECT auth.uid()) = user_id)"
    )
    op.execute(
        "CREATE POLICY rolefit_ai_usage_logs_insert ON public.ai_usage_logs FOR INSERT "
        "WITH CHECK ((SELECT auth.uid()) = user_id)"
    )

    op.execute("""
        CREATE FUNCTION public.rolefit_touch_candidate_profile() RETURNS trigger
        LANGUAGE plpgsql SET search_path = '' AS $$
        BEGIN
            NEW.updated_at := statement_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_candidate_profile() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER rolefit_touch_candidate_profiles "
        "BEFORE UPDATE ON public.candidate_profiles "
        "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_candidate_profile()"
    )


def downgrade() -> None:
    op.drop_index("ix_ai_usage_logs_user_created_at", table_name="ai_usage_logs", schema="public")
    op.drop_table("ai_usage_logs", schema="public")
    op.drop_index("ix_candidate_profiles_user_id", table_name="candidate_profiles", schema="public")
    op.drop_table("candidate_profiles", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_candidate_profile()")
