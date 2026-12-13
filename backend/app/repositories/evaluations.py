from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.evaluation import (
    AnswerEvaluation,
    InterviewEvaluationRun,
    PerformanceReport,
)
from app.models.interview import InterviewSession


def get_run_by_fingerprint(
    session: Session,
    user_id: UUID,
    session_id: UUID,
    source_fingerprint: str,
) -> InterviewEvaluationRun | None:
    stmt = (
        select(InterviewEvaluationRun)
        .where(
            InterviewEvaluationRun.user_id == user_id,
            InterviewEvaluationRun.session_id == session_id,
            InterviewEvaluationRun.source_fingerprint == source_fingerprint,
        )
        .order_by(InterviewEvaluationRun.created_at.desc())
    )
    return session.scalar(stmt)


def get_latest_run_for_session(
    session: Session,
    user_id: UUID,
    session_id: UUID,
) -> InterviewEvaluationRun | None:
    stmt = (
        select(InterviewEvaluationRun)
        .where(
            InterviewEvaluationRun.user_id == user_id,
            InterviewEvaluationRun.session_id == session_id,
        )
        .order_by(InterviewEvaluationRun.evaluation_version.desc())
    )
    return session.scalar(stmt)


def next_evaluation_version(session: Session, user_id: UUID, session_id: UUID) -> int:
    current_max = session.scalar(
        select(func.max(InterviewEvaluationRun.evaluation_version)).where(
            InterviewEvaluationRun.user_id == user_id,
            InterviewEvaluationRun.session_id == session_id,
        )
    )
    return int(current_max or 0) + 1


def create_evaluation_run(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    evaluation_version: int,
    source_fingerprint: str,
    rubric_version: str,
    scoring_methodology_version: str,
    prompt_version: str,
    provider: str,
    model: str,
    status: str,
    total_eligible_answers: int,
    started_at,
) -> InterviewEvaluationRun:
    run = InterviewEvaluationRun(
        user_id=user_id,
        session_id=session_id,
        evaluation_version=evaluation_version,
        source_fingerprint=source_fingerprint,
        rubric_version=rubric_version,
        scoring_methodology_version=scoring_methodology_version,
        prompt_version=prompt_version,
        provider=provider,
        model=model,
        status=status,
        total_eligible_answers=total_eligible_answers,
        started_at=started_at,
    )
    session.add(run)
    session.flush()
    return run


def get_run_for_user(
    session: Session,
    user_id: UUID,
    evaluation_id: UUID,
) -> InterviewEvaluationRun | None:
    return session.scalar(
        select(InterviewEvaluationRun).where(
            InterviewEvaluationRun.id == evaluation_id,
            InterviewEvaluationRun.user_id == user_id,
        )
    )


def list_answer_evaluations_for_run(
    session: Session,
    user_id: UUID,
    evaluation_id: UUID,
) -> list[AnswerEvaluation]:
    return list(
        session.scalars(
            select(AnswerEvaluation).where(
                AnswerEvaluation.evaluation_run_id == evaluation_id,
                AnswerEvaluation.user_id == user_id,
            )
        ).all()
    )


def upsert_answer_evaluation(
    session: Session,
    *,
    user_id: UUID,
    evaluation_run_id: UUID,
    session_id: UUID,
    question_id: UUID,
    answer_id: UUID | None,
    payload: dict,
) -> AnswerEvaluation:
    existing = session.scalar(
        select(AnswerEvaluation).where(
            AnswerEvaluation.evaluation_run_id == evaluation_run_id,
            AnswerEvaluation.question_id == question_id,
            AnswerEvaluation.user_id == user_id,
        )
    )
    if existing is None:
        rec = AnswerEvaluation(
            user_id=user_id,
            evaluation_run_id=evaluation_run_id,
            session_id=session_id,
            question_id=question_id,
            answer_id=answer_id,
            **payload,
        )
        session.add(rec)
        session.flush()
        return rec

    for k, v in payload.items():
        setattr(existing, k, v)
    session.flush()
    return existing


def upsert_performance_report(
    session: Session,
    *,
    user_id: UUID,
    session_id: UUID,
    evaluation_run_id: UUID,
    report_version: int,
    scoring_methodology_version: str,
    metrics: dict,
    synthesis: dict,
) -> PerformanceReport:
    existing = session.scalar(
        select(PerformanceReport).where(
            PerformanceReport.evaluation_run_id == evaluation_run_id,
            PerformanceReport.user_id == user_id,
        )
    )
    fields = {
        "report_version": report_version,
        "scoring_methodology_version": scoring_methodology_version,
        "primary_answer_quality": metrics["primary_answer_quality"],
        "primary_answer_coverage": metrics["primary_answer_coverage"],
        "primary_coverage_adjusted_score": metrics["primary_coverage_adjusted_score"],
        "followup_answer_quality": metrics["followup_answer_quality"],
        "category_scores": metrics["category_scores"],
        "completion_statistics": metrics["completion_statistics"],
        "evaluation_coverage": metrics["evaluation_coverage"],
        "strengths": synthesis["strengths"],
        "improvement_areas": synthesis["improvement_areas"],
        "preparation_plan": synthesis["preparation_plan"],
        "assessment_limitations": synthesis["assessment_limitations"],
    }
    if existing is None:
        report = PerformanceReport(
            user_id=user_id,
            session_id=session_id,
            evaluation_run_id=evaluation_run_id,
            **fields,
        )
        session.add(report)
        session.flush()
        return report

    for k, v in fields.items():
        setattr(existing, k, v)
    session.flush()
    return existing


def get_report_by_run(
    session: Session,
    user_id: UUID,
    evaluation_run_id: UUID,
) -> PerformanceReport | None:
    return session.scalar(
        select(PerformanceReport).where(
            PerformanceReport.evaluation_run_id == evaluation_run_id,
            PerformanceReport.user_id == user_id,
        )
    )


def list_reports_for_user(
    session: Session,
    user_id: UUID,
    *,
    limit: int = 20,
    offset: int = 0,
    role_filter: str | None = None,
    interview_type: str | None = None,
    difficulty: str | None = None,
) -> tuple[list[tuple[PerformanceReport, InterviewSession, InterviewEvaluationRun]], int]:
    stmt = (
        select(PerformanceReport, InterviewSession, InterviewEvaluationRun)
        .join(InterviewSession, PerformanceReport.session_id == InterviewSession.id)
        .join(
            InterviewEvaluationRun,
            PerformanceReport.evaluation_run_id == InterviewEvaluationRun.id,
        )
        .where(PerformanceReport.user_id == user_id)
    )
    if role_filter:
        stmt = stmt.where(InterviewSession.target_role.ilike(f"%{role_filter.strip()}%"))
    if interview_type:
        stmt = stmt.where(InterviewSession.configuration["interview_type"].astext == interview_type)
    if difficulty:
        stmt = stmt.where(InterviewSession.configuration["difficulty"].astext == difficulty)

    all_rows = list(session.execute(stmt.order_by(PerformanceReport.created_at.desc())).all())
    total = len(all_rows)
    sliced = all_rows[offset : offset + limit]
    return [(r, s, er) for r, s, er in sliced], total


def get_report_by_id_for_user(
    session: Session,
    user_id: UUID,
    report_id: UUID,
) -> tuple[PerformanceReport, InterviewSession, InterviewEvaluationRun] | None:
    row = session.execute(
        select(PerformanceReport, InterviewSession, InterviewEvaluationRun)
        .join(InterviewSession, PerformanceReport.session_id == InterviewSession.id)
        .join(
            InterviewEvaluationRun,
            PerformanceReport.evaluation_run_id == InterviewEvaluationRun.id,
        )
        .where(PerformanceReport.id == report_id, PerformanceReport.user_id == user_id)
    ).first()
    if row is None:
        return None
    return row[0], row[1], row[2]
