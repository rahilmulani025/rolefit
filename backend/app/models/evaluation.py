from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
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
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.profile import Base


class InterviewEvaluationRun(Base):
    __tablename__ = "interview_evaluation_runs"
    __table_args__ = (
        Index("ix_eval_runs_user_session", "user_id", "session_id", "created_at"),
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
    evaluation_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(20), nullable=False)
    scoring_methodology_version: Mapped[str] = mapped_column(String(40), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    total_eligible_answers: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evaluated_answer_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_answer_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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


class AnswerEvaluation(Base):
    __tablename__ = "answer_evaluations"
    __table_args__ = (
        UniqueConstraint("evaluation_run_id", "question_id", name="uq_answer_evals_run_question"),
        Index("ix_answer_evals_run", "evaluation_run_id"),
        {"schema": "public"},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
    )
    evaluation_run_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_evaluation_runs.id", ondelete="CASCADE"),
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
    answer_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("public.interview_answers.id", ondelete="SET NULL"),
        nullable=True,
    )
    rubric_id: Mapped[str] = mapped_column(String(48), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(20), nullable=False)
    criterion_assessments: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    concept_assessments: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    evidence_references: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    strengths: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    improvement_areas: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    study_topics: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    assessment_limitations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    weighted_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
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


class PerformanceReport(Base):
    __tablename__ = "performance_reports"
    __table_args__ = (
        UniqueConstraint("evaluation_run_id", name="uq_perf_reports_run"),
        Index("ix_perf_reports_user_created", "user_id", "created_at"),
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
    evaluation_run_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("public.interview_evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    report_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    scoring_methodology_version: Mapped[str] = mapped_column(String(40), nullable=False)
    primary_answer_quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    primary_answer_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    primary_coverage_adjusted_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    followup_answer_quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    category_scores: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    completion_statistics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    evaluation_coverage: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    strengths: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    improvement_areas: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    preparation_plan: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    assessment_limitations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
