"""Create resumes, resume_extractions, RLS policies, and storage write/delete policies."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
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

revision = "0002_resumes"
down_revision = "0001_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column("original_filename", String(255), nullable=False),
        Column("display_name", String(150), nullable=False),
        Column("storage_path", String(512), nullable=False, unique=True),
        Column("content_type", String(120), nullable=False),
        Column("file_size", Integer, nullable=False),
        Column("checksum", String(64), nullable=False),
        Column("processing_status", String(32), nullable=False),
        Column("processing_error", Text, nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "display_name = btrim(display_name) AND char_length(display_name) BETWEEN 1 AND 150",
            name="resumes_display_name_check",
        ),
        CheckConstraint(
            "file_size > 0 AND file_size <= 5242880",
            name="resumes_file_size_check",
        ),
        CheckConstraint(
            "processing_status IN ('uploaded', 'processing', 'completed', "
            "'completed_with_warnings', 'failed')",
            name="resumes_processing_status_check",
        ),
        UniqueConstraint("user_id", "checksum", name="uq_resumes_user_checksum"),
        schema="public",
    )
    op.create_index(
        "ix_resumes_user_created_at",
        "resumes",
        ["user_id", "created_at"],
        schema="public",
    )

    op.create_table(
        "resume_extractions",
        Column("id", Uuid, primary_key=True),
        Column(
            "resume_id",
            Uuid,
            ForeignKey("public.resumes.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        Column("user_id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        Column("extraction_method", String(32), nullable=False),
        Column("parser_version", String(64), nullable=False),
        Column("raw_text", Text, nullable=False),
        Column("normalized_text", Text, nullable=False),
        Column("detected_sections", JSONB, nullable=False),
        Column("extraction_metadata", JSONB, nullable=False),
        Column("warnings", JSONB, nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "extraction_method IN ('pymupdf', 'python_docx')",
            name="resume_extractions_method_check",
        ),
        schema="public",
    )
    op.create_index(
        "ix_resume_extractions_user_id",
        "resume_extractions",
        ["user_id"],
        schema="public",
    )

    # RLS, least-privilege grants, and update triggers for resumes & resume_extractions.
    for table in ("resumes", "resume_extractions"):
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

    op.execute("""
        CREATE FUNCTION public.rolefit_touch_resume_updated_at() RETURNS trigger
        LANGUAGE plpgsql SET search_path = '' AS $$
        BEGIN
            NEW.updated_at := statement_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_resume_updated_at() FROM PUBLIC")
    op.execute(
        "CREATE TRIGGER rolefit_touch_resumes BEFORE UPDATE ON public.resumes "
        "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_resume_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER rolefit_touch_resume_extractions "
        "BEFORE UPDATE ON public.resume_extractions "
        "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_resume_updated_at()"
    )

    # Storage policies for authenticated owner writes and deletes in private resumes bucket.
    op.execute("""
        CREATE POLICY rolefit_resume_insert_own ON storage.objects FOR INSERT TO authenticated
        WITH CHECK (
            bucket_id = 'resumes'
            AND (storage.foldername(name))[1] = (SELECT auth.uid()::text)
        )
    """)
    op.execute("""
        CREATE POLICY rolefit_resume_delete_own ON storage.objects FOR DELETE TO authenticated
        USING (
            bucket_id = 'resumes'
            AND (storage.foldername(name))[1] = (SELECT auth.uid()::text)
            AND owner_id = (SELECT auth.uid()::text)
        )
    """)


def downgrade() -> None:
    op.execute("DROP POLICY rolefit_resume_delete_own ON storage.objects")
    op.execute("DROP POLICY rolefit_resume_insert_own ON storage.objects")
    op.drop_index("ix_resume_extractions_user_id", table_name="resume_extractions", schema="public")
    op.drop_table("resume_extractions", schema="public")
    op.drop_index("ix_resumes_user_created_at", table_name="resumes", schema="public")
    op.drop_table("resumes", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_resume_updated_at()")
