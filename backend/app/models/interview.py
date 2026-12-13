from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.profile import Base


class InterviewSession(Base):
    __tablename__ = "interview_sessions"
    __table_args__ = (
        Index("ix_interview_sessions_user_created", "user_id", "created_at"),
        Index("ix_interview_sessions_user_status", "user_id", "status"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    candidate_profile_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.candidate_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    analysis_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.analyses.id", ondelete="SET NULL"),
        nullable=True,
    )
    resume_version_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.resume_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    context_type: Mapped[str] = mapped_column(String(32), nullable=False)
    context_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    target_role: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")
    generation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    current_question_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    primary_question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    followup_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    answered_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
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


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"
    __table_args__ = (
        Index("ix_interview_questions_session_seq", "session_id", "sequence_number"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(24), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    source_references: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    expected_concepts: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    evaluation_criteria: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    parent_question_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.interview_questions.id", ondelete="CASCADE"),
        nullable=True,
    )
    is_followup: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    generation_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class InterviewAnswer(Base):
    __tablename__ = "interview_answers"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_interview_answers_session_question"),
        Index("ix_interview_answers_session", "session_id"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    answer_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unanswered")
    input_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="typed", server_default="typed"
    )
    input_metadata: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class InterviewAdaptiveDecision(Base):
    __tablename__ = "interview_adaptive_decisions"
    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "triggering_answer_id",
            name="uq_adaptive_decisions_session_trigger",
        ),
        Index("ix_adaptive_decisions_session", "session_id", "created_at"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    triggering_answer_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_answers.id", ondelete="CASCADE"),
        nullable=False,
    )
    policy_version: Mapped[str] = mapped_column(String(40), nullable=False)
    recent_assessment_refs: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    recent_average_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_difficulty: Mapped[str] = mapped_column(String(24), nullable=False)
    new_difficulty: Mapped[str] = mapped_column(String(24), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(48), nullable=False)
    affected_question_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.interview_questions.id", ondelete="SET NULL"),
        nullable=True,
    )
    application_status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
