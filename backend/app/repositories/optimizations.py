from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.job_analysis import Analysis, TargetJob
from app.models.optimization import (
    OptimizationRecommendation,
    OptimizationSession,
    ResumeVersion,
)
from app.models.resume import Resume


def create_optimization_session(
    session: Session,
    *,
    user_id: UUID,
    analysis_id: UUID,
    resume_id: UUID,
    candidate_profile_id: UUID,
    source_fingerprint: str,
    baseline_document: dict,
    current_document: dict,
    schema_version: str,
    generation_status: str,
    provider: str,
    model: str,
    prompt_version: str,
    baseline_score_snapshot: dict,
    warnings: list[str],
    recommendations_payloads: list[dict],
) -> tuple[OptimizationSession, list[OptimizationRecommendation]]:
    opt_session = OptimizationSession(
        user_id=user_id,
        analysis_id=analysis_id,
        resume_id=resume_id,
        candidate_profile_id=candidate_profile_id,
        source_fingerprint=source_fingerprint,
        baseline_document=baseline_document,
        current_document=current_document,
        schema_version=schema_version,
        generation_status=generation_status,
        review_status="in_review",
        provider=provider,
        model=model,
        prompt_version=prompt_version,
        baseline_score_snapshot=baseline_score_snapshot,
        warnings=warnings,
    )
    session.add(opt_session)
    session.flush()

    recs: list[OptimizationRecommendation] = []
    for item in recommendations_payloads:
        rec = OptimizationRecommendation(
            user_id=user_id,
            optimization_session_id=opt_session.id,
            **item,
        )
        session.add(rec)
        recs.append(rec)
    session.flush()
    return opt_session, recs


def get_optimization_session_for_user(
    session: Session,
    user_id: UUID,
    optimization_id: UUID,
) -> (
    tuple[OptimizationSession, list[OptimizationRecommendation], Analysis, TargetJob, Resume] | None
):
    stmt = (
        select(OptimizationSession, Analysis, TargetJob, Resume)
        .join(Analysis, OptimizationSession.analysis_id == Analysis.id)
        .join(TargetJob, Analysis.target_job_id == TargetJob.id)
        .join(Resume, OptimizationSession.resume_id == Resume.id)
        .where(
            OptimizationSession.id == optimization_id,
            OptimizationSession.user_id == user_id,
        )
    )
    row = session.execute(stmt).first()
    if row is None:
        return None
    opt_session, analysis, target_job, resume = row
    recs_stmt = (
        select(OptimizationRecommendation)
        .where(
            OptimizationRecommendation.optimization_session_id == opt_session.id,
            OptimizationRecommendation.user_id == user_id,
        )
        .order_by(OptimizationRecommendation.created_at.asc(), OptimizationRecommendation.id.asc())
    )
    recs = list(session.scalars(recs_stmt).all())
    return opt_session, recs, analysis, target_job, resume


def list_optimization_sessions_for_user(
    session: Session,
    user_id: UUID,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[tuple[OptimizationSession, TargetJob, Resume, int, int]], int]:
    total = int(
        session.scalar(
            select(func.count())
            .select_from(OptimizationSession)
            .where(OptimizationSession.user_id == user_id)
        )
        or 0
    )
    stmt = (
        select(OptimizationSession, Analysis, TargetJob, Resume)
        .join(Analysis, OptimizationSession.analysis_id == Analysis.id)
        .join(TargetJob, Analysis.target_job_id == TargetJob.id)
        .join(Resume, OptimizationSession.resume_id == Resume.id)
        .where(OptimizationSession.user_id == user_id)
        .order_by(OptimizationSession.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = session.execute(stmt).all()
    results: list[tuple[OptimizationSession, TargetJob, Resume, int, int]] = []
    for opt_session, _analysis, target_job, resume in rows:
        rec_total = int(
            session.scalar(
                select(func.count())
                .select_from(OptimizationRecommendation)
                .where(OptimizationRecommendation.optimization_session_id == opt_session.id)
            )
            or 0
        )
        accepted_total = int(
            session.scalar(
                select(func.count())
                .select_from(OptimizationRecommendation)
                .where(
                    OptimizationRecommendation.optimization_session_id == opt_session.id,
                    OptimizationRecommendation.review_status.in_(["accepted", "edited"]),
                )
            )
            or 0
        )
        results.append((opt_session, target_job, resume, rec_total, accepted_total))
    return results, total


def get_recommendation_for_user(
    session: Session,
    user_id: UUID,
    optimization_id: UUID,
    rec_id: UUID,
) -> OptimizationRecommendation | None:
    stmt = select(OptimizationRecommendation).where(
        OptimizationRecommendation.id == rec_id,
        OptimizationRecommendation.optimization_session_id == optimization_id,
        OptimizationRecommendation.user_id == user_id,
    )
    return session.scalar(stmt)


def next_resume_version_number(session: Session, user_id: UUID, resume_id: UUID) -> int:
    current_max = session.scalar(
        select(func.max(ResumeVersion.version_number)).where(
            ResumeVersion.user_id == user_id,
            ResumeVersion.resume_id == resume_id,
        )
    )
    return int(current_max or 0) + 1


def create_resume_version(
    session: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    optimization_session_id: UUID | None,
    analysis_id: UUID | None,
    version_name: str,
    version_number: int,
    document_data: dict,
    schema_version: str,
    score_snapshot: dict | None,
    accepted_recommendation_ids: list[str],
) -> ResumeVersion:
    version = ResumeVersion(
        user_id=user_id,
        resume_id=resume_id,
        optimization_session_id=optimization_session_id,
        analysis_id=analysis_id,
        version_name=version_name,
        version_number=version_number,
        document_data=document_data,
        schema_version=schema_version,
        score_snapshot=score_snapshot,
        accepted_recommendation_ids=accepted_recommendation_ids,
    )
    session.add(version)
    session.flush()
    return version


def list_resume_versions_for_user(
    session: Session,
    user_id: UUID,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[tuple[ResumeVersion, Resume | None, TargetJob | None]], int]:
    total = int(
        session.scalar(
            select(func.count()).select_from(ResumeVersion).where(ResumeVersion.user_id == user_id)
        )
        or 0
    )
    stmt = (
        select(ResumeVersion, Resume, TargetJob)
        .outerjoin(Resume, ResumeVersion.resume_id == Resume.id)
        .outerjoin(Analysis, ResumeVersion.analysis_id == Analysis.id)
        .outerjoin(TargetJob, Analysis.target_job_id == TargetJob.id)
        .where(ResumeVersion.user_id == user_id)
        .order_by(ResumeVersion.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = session.execute(stmt).all()
    return [(v, r, tj) for v, r, tj in rows], total


def get_resume_version_for_user(
    session: Session,
    user_id: UUID,
    version_id: UUID,
) -> tuple[ResumeVersion, Resume | None, TargetJob | None] | None:
    stmt = (
        select(ResumeVersion, Resume, TargetJob)
        .outerjoin(Resume, ResumeVersion.resume_id == Resume.id)
        .outerjoin(Analysis, ResumeVersion.analysis_id == Analysis.id)
        .outerjoin(TargetJob, Analysis.target_job_id == TargetJob.id)
        .where(ResumeVersion.id == version_id, ResumeVersion.user_id == user_id)
    )
    row = session.execute(stmt).first()
    if row is None:
        return None
    return row[0], row[1], row[2]


def delete_resume_version_for_user(
    session: Session,
    user_id: UUID,
    version_id: UUID,
) -> bool:
    version = session.scalar(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == user_id,
        )
    )
    if version is None:
        return False
    session.delete(version)
    session.flush()
    return True
