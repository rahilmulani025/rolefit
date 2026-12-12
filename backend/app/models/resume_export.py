from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.profile import Base


class ResumeDesign(Base):
    __tablename__ = "resume_designs"
    __table_args__ = (
        Index("ix_resume_designs_user_version", "user_id", "resume_version_id", unique=True),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_version_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.resume_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    template_id: Mapped[str] = mapped_column(String(32), nullable=False)
    template_version: Mapped[str] = mapped_column(String(20), nullable=False)
    formatting_settings: Mapped[dict] = mapped_column(JSONB, nullable=False)
    section_order: Mapped[list] = mapped_column(JSONB, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ResumeExport(Base):
    __tablename__ = "resume_exports"
    __table_args__ = (
        Index(
            "ix_resume_exports_user_version_created", "user_id", "resume_version_id", "created_at"
        ),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_version_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.resume_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_design_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.resume_designs.id", ondelete="SET NULL"),
        nullable=True,
    )
    template_id: Mapped[str] = mapped_column(String(32), nullable=False)
    template_version: Mapped[str] = mapped_column(String(20), nullable=False)
    output_format: Mapped[str] = mapped_column(String(16), nullable=False)
    renderer_version: Mapped[str] = mapped_column(String(40), nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    file_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    validation_result: Mapped[dict] = mapped_column(JSONB, nullable=False)
    readability_report: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
