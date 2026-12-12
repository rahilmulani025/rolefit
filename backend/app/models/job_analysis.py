from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.candidate_profile import CandidateProfile
from app.models.profile import Base
from app.models.resume import Resume

ANALYSIS_STATUS_CHECK = "analysis_status IN ('completed', 'completed_with_warnings', 'failed')"


class TargetJob(Base):
    __tablename__ = "target_jobs"
    __table_args__ = (
        CheckConstraint(
            "role_title = btrim(role_title) AND char_length(role_title) BETWEEN 2 AND 200",
            name="target_jobs_role_title_check",
        ),
        Index("ix_target_jobs_user_checksum", "user_id", "description_checksum"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False
    )
    role_title: Mapped[str] = mapped_column(String(200), nullable=False)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    description_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JobRequirementRecord(Base):
    __tablename__ = "job_requirements"
    __table_args__ = (
        Index("ix_job_requirements_user_job", "user_id", "target_job_id"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False
    )
    target_job_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey(TargetJob.id, ondelete="CASCADE"), nullable=False
    )
    schema_version: Mapped[str] = mapped_column(String(20), nullable=False)
    requirements_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    source_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint(ANALYSIS_STATUS_CHECK, name="analyses_status_check"),
        Index("ix_analyses_user_created_at", "user_id", "created_at"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False
    )
    resume_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey(Resume.id, ondelete="CASCADE"), nullable=False
    )
    candidate_profile_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey(CandidateProfile.id, ondelete="CASCADE"), nullable=False
    )
    target_job_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey(TargetJob.id, ondelete="CASCADE"), nullable=False
    )
    job_requirements_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey(JobRequirementRecord.id, ondelete="CASCADE"), nullable=False
    )
    candidate_profile_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    analysis_status: Mapped[str] = mapped_column(String(32), nullable=False)
    matching_version: Mapped[str] = mapped_column(String(64), nullable=False)
    scoring_version: Mapped[str] = mapped_column(String(64), nullable=False)
    component_scores: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    default_weights: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    effective_weights: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    interpretation: Mapped[str] = mapped_column(String(40), nullable=False)
    assessment_coverage: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    match_results: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    gap_analysis: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    improvement_opportunities: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
