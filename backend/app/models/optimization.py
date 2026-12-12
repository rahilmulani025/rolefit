from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.profile import Base


class OptimizationSession(Base):
    __tablename__ = "optimization_sessions"
    __table_args__ = (
        Index("ix_optimization_sessions_user_created", "user_id", "created_at"),
        Index("ix_optimization_sessions_analysis", "analysis_id"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    analysis_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.analyses.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.resumes.id", ondelete="CASCADE"),
        nullable=False,
    )
    candidate_profile_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.candidate_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    baseline_document: Mapped[dict] = mapped_column(JSONB, nullable=False)
    current_document: Mapped[dict] = mapped_column(JSONB, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(20), nullable=False)
    generation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_review")
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    baseline_score_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    comparison_score_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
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


class OptimizationRecommendation(Base):
    __tablename__ = "optimization_recommendations"
    __table_args__ = (
        Index("ix_opt_recs_session_created", "optimization_session_id", "created_at"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    optimization_session_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.optimization_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    target_section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entry_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    original_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_content: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    candidate_evidence_references: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    job_requirement_references: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    factual_claims: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    validation_warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    user_edited_content: Mapped[str | None] = mapped_column(Text, nullable=True)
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


class ResumeVersion(Base):
    __tablename__ = "resume_versions"
    __table_args__ = (
        CheckConstraint(
            "version_name = btrim(version_name) AND char_length(version_name) BETWEEN 2 AND 160",
            name="resume_versions_name_check",
        ),
        Index("ix_resume_versions_user_created", "user_id", "created_at"),
        Index("ix_resume_versions_resume", "resume_id", "version_number"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.resumes.id", ondelete="CASCADE"),
        nullable=False,
    )
    optimization_session_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.optimization_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    analysis_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.analyses.id", ondelete="SET NULL"),
        nullable=True,
    )
    version_name: Mapped[str] = mapped_column(String(160), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    document_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(20), nullable=False)
    score_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    accepted_recommendation_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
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
