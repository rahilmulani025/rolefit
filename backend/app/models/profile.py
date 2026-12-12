from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    String,
    Table,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# Metadata reference only. Alembic excludes Supabase-managed tables.
Table(
    "users",
    Base.metadata,
    Column("id", Uuid, primary_key=True),
    schema="auth",
    info={"managed_externally": True},
)

CAREER_STAGE_CHECK = (
    "career_stage IN ('student', 'fresh_graduate', 'early_career_professional', "
    "'working_professional', 'other')"
)
FULL_NAME_CHECK = "full_name = btrim(full_name) AND char_length(full_name) BETWEEN 2 AND 100"


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(FULL_NAME_CHECK, name="profiles_full_name_check"),
        CheckConstraint(CAREER_STAGE_CHECK, name="profiles_career_stage_check"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str | None] = mapped_column(String(100))
    career_stage: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
