"""Create resume_designs and resume_exports with forced RLS."""

from alembic import op
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_resume_exports"
down_revision = "0005_resume_optimization"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_designs",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "resume_version_id",
            Uuid,
            ForeignKey("public.resume_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column("template_id", String(32), nullable=False),
        Column("template_version", String(20), nullable=False),
        Column("formatting_settings", JSONB, nullable=False),
        Column("section_order", JSONB, nullable=False),
        Column("revision", Integer, nullable=False, server_default="1"),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_resume_designs_user_version",
        "resume_designs",
        ["user_id", "resume_version_id"],
        unique=True,
        schema="public",
    )

    op.create_table(
        "resume_exports",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column(
            "resume_version_id",
            Uuid,
            ForeignKey("public.resume_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        Column(
            "resume_design_id",
            Uuid,
            ForeignKey("public.resume_designs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        Column("template_id", String(32), nullable=False),
        Column("template_version", String(20), nullable=False),
        Column("output_format", String(16), nullable=False),
        Column("renderer_version", String(40), nullable=False),
        Column("source_fingerprint", String(64), nullable=False),
        Column("file_checksum", String(64), nullable=False),
        Column("file_size", Integer, nullable=False),
        Column("page_count", Integer, nullable=True),
        Column("validation_status", String(24), nullable=False),
        Column("validation_result", JSONB, nullable=False),
        Column("readability_report", JSONB, nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        schema="public",
    )
    op.create_index(
        "ix_resume_exports_user_version_created",
        "resume_exports",
        ["user_id", "resume_version_id", "created_at"],
        schema="public",
    )

    op.execute("""
        CREATE OR REPLACE FUNCTION public.rolefit_touch_resume_design_updated_at()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_resume_design_updated_at() FROM PUBLIC")

    for table in ("resume_designs", "resume_exports"):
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
        "CREATE TRIGGER rolefit_touch_resume_designs "
        "BEFORE UPDATE ON public.resume_designs "
        "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_resume_design_updated_at()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER rolefit_touch_resume_designs ON public.resume_designs")
    op.drop_index(
        "ix_resume_exports_user_version_created", table_name="resume_exports", schema="public"
    )
    op.drop_table("resume_exports", schema="public")
    op.drop_index("ix_resume_designs_user_version", table_name="resume_designs", schema="public")
    op.drop_table("resume_designs", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_resume_design_updated_at()")
