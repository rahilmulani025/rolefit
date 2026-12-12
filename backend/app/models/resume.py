from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.profile import Base

MAX_RESUME_BYTES = 5_242_880

RESUME_STATUS_CHECK = (
    "processing_status IN ('uploaded', 'processing', 'completed', "
    "'completed_with_warnings', 'failed')"
)
RESUME_DISPLAY_NAME_CHECK = (
    "display_name = btrim(display_name) AND char_length(display_name) BETWEEN 1 AND 150"
)
RESUME_SIZE_CHECK = f"file_size > 0 AND file_size <= {MAX_RESUME_BYTES}"
EXTRACTION_METHOD_CHECK = "extraction_method IN ('pymupdf', 'python_docx')"


class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (
        CheckConstraint(RESUME_DISPLAY_NAME_CHECK, name="resumes_display_name_check"),
        CheckConstraint(RESUME_SIZE_CHECK, name="resumes_file_size_check"),
        CheckConstraint(RESUME_STATUS_CHECK, name="resumes_processing_status_check"),
        UniqueConstraint("user_id", "checksum", name="uq_resumes_user_checksum"),
        Index("ix_resumes_user_created_at", "user_id", "created_at"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="uploaded")
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ResumeExtraction(Base):
    __tablename__ = "resume_extractions"
    __table_args__ = (
        CheckConstraint(EXTRACTION_METHOD_CHECK, name="resume_extractions_method_check"),
        Index("ix_resume_extractions_user_id", "user_id"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    resume_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey(Resume.id, ondelete="CASCADE"), nullable=False, unique=True
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False
    )
    extraction_method: Mapped[str] = mapped_column(String(32), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=False)
    detected_sections: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    extraction_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    warnings: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
