"""Create owned profiles and scoped private resume reads."""

from alembic import op
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    String,
    Uuid,
    func,
)

revision = "0001_profiles"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "profiles",
        Column("id", Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True),
        Column("full_name", String(100)),
        Column("career_stage", String(32)),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint(
            "full_name = btrim(full_name) AND char_length(full_name) BETWEEN 2 AND 100",
            name="profiles_full_name_check",
        ),
        CheckConstraint(
            "career_stage IN ('student', 'fresh_graduate', 'early_career_professional', "
            "'working_professional', 'other')",
            name="profiles_career_stage_check",
        ),
        schema="public",
    )
    op.execute("ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.profiles FORCE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.profiles FROM PUBLIC, anon, authenticated, service_role")
    op.execute("GRANT SELECT ON public.profiles TO authenticated")
    op.execute("GRANT UPDATE (full_name, career_stage) ON public.profiles TO authenticated")
    op.execute(
        "CREATE POLICY rolefit_profile_select ON public.profiles FOR SELECT "
        "USING ((SELECT auth.uid()) = id)"
    )
    op.execute(
        "CREATE POLICY rolefit_profile_insert ON public.profiles FOR INSERT "
        "WITH CHECK ((SELECT auth.uid()) = id)"
    )
    op.execute(
        "CREATE POLICY rolefit_profile_update ON public.profiles FOR UPDATE "
        "USING ((SELECT auth.uid()) = id) WITH CHECK ((SELECT auth.uid()) = id)"
    )
    op.execute("""
        CREATE FUNCTION public.rolefit_touch_profile() RETURNS trigger
        LANGUAGE plpgsql SET search_path = '' AS $$
        BEGIN
            NEW.updated_at := statement_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    op.execute(
        "CREATE TRIGGER rolefit_touch_profile BEFORE UPDATE ON public.profiles "
        "FOR EACH ROW EXECUTE FUNCTION public.rolefit_touch_profile()"
    )
    op.execute("REVOKE ALL ON FUNCTION public.rolefit_touch_profile() FROM PUBLIC")
    op.execute("""
        CREATE POLICY rolefit_resume_read_own ON storage.objects FOR SELECT TO authenticated
        USING (
            bucket_id = 'resumes'
            AND (storage.foldername(name))[1] = (SELECT auth.uid()::text)
            AND owner_id = (SELECT auth.uid()::text)
        )
    """)


def downgrade() -> None:
    op.execute("DROP POLICY rolefit_resume_read_own ON storage.objects")
    op.drop_table("profiles", schema="public")
    op.execute("DROP FUNCTION public.rolefit_touch_profile()")
