from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.job_analysis import Analysis, JobRequirementRecord, TargetJob
from app.models.resume import Resume


def get_or_create_target_job(
    session: Session,
    *,
    user_id: UUID,
    role_title: str,
    company_name: str | None,
    location: str | None,
    job_description: str,
    description_checksum: str,
) -> TargetJob:
    existing = session.scalar(
        select(TargetJob).where(
            TargetJob.user_id == user_id,
            TargetJob.description_checksum == description_checksum,
            TargetJob.role_title == role_title,
        )
    )
    if existing is not None:
        return existing

    job = TargetJob(
        id=uuid4(),
        user_id=user_id,
        role_title=role_title,
        company_name=company_name,
        location=location,
        job_description=job_description,
        description_checksum=description_checksum,
    )
    session.add(job)
    session.flush()
    session.refresh(job)
    return job


def get_cached_job_requirements(
    session: Session,
    *,
    user_id: UUID,
    target_job_id: UUID,
    source_checksum: str,
    prompt_version: str,
    schema_version: str,
) -> JobRequirementRecord | None:
    return session.scalar(
        select(JobRequirementRecord).where(
            JobRequirementRecord.user_id == user_id,
            JobRequirementRecord.target_job_id == target_job_id,
            JobRequirementRecord.source_checksum == source_checksum,
            JobRequirementRecord.prompt_version == prompt_version,
            JobRequirementRecord.schema_version == schema_version,
        )
    )


def create_job_requirements(
    session: Session,
    *,
    user_id: UUID,
    target_job_id: UUID,
    schema_version: str,
    requirements_data: dict,
    provider: str,
    model: str,
    prompt_version: str,
    source_checksum: str,
    warnings: list[str],
) -> JobRequirementRecord:
    rec = JobRequirementRecord(
        id=uuid4(),
        user_id=user_id,
        target_job_id=target_job_id,
        schema_version=schema_version,
        requirements_data=requirements_data,
        provider=provider,
        model=model,
        prompt_version=prompt_version,
        source_checksum=source_checksum,
        warnings=warnings,
    )
    session.add(rec)
    session.flush()
    session.refresh(rec)
    return rec


def get_cached_analysis(
    session: Session, *, user_id: UUID, source_fingerprint: str
) -> Analysis | None:
    return session.scalar(
        select(Analysis).where(
            Analysis.user_id == user_id,
            Analysis.source_fingerprint == source_fingerprint,
            Analysis.analysis_status != "failed",
        )
    )


def create_analysis(
    session: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    candidate_profile_id: UUID,
    target_job_id: UUID,
    job_requirements_id: UUID,
    candidate_profile_snapshot: dict,
    source_fingerprint: str,
    analysis_status: str,
    matching_version: str,
    scoring_version: str,
    component_scores: dict,
    default_weights: dict,
    effective_weights: dict,
    overall_score: float | None,
    interpretation: str,
    assessment_coverage: dict,
    match_results: list[dict],
    gap_analysis: dict,
    improvement_opportunities: list[dict],
    warnings: list[str],
) -> Analysis:
    analysis = Analysis(
        id=uuid4(),
        user_id=user_id,
        resume_id=resume_id,
        candidate_profile_id=candidate_profile_id,
        target_job_id=target_job_id,
        job_requirements_id=job_requirements_id,
        candidate_profile_snapshot=candidate_profile_snapshot,
        source_fingerprint=source_fingerprint,
        analysis_status=analysis_status,
        matching_version=matching_version,
        scoring_version=scoring_version,
        component_scores=component_scores,
        default_weights=default_weights,
        effective_weights=effective_weights,
        overall_score=overall_score,
        interpretation=interpretation,
        assessment_coverage=assessment_coverage,
        match_results=match_results,
        gap_analysis=gap_analysis,
        improvement_opportunities=improvement_opportunities,
        warnings=warnings,
    )
    session.add(analysis)
    session.flush()
    session.refresh(analysis)
    return analysis


def list_analyses(
    session: Session, user_id: UUID, *, limit: int = 20, offset: int = 0
) -> tuple[list[tuple[Analysis, TargetJob, Resume]], int]:
    total = (
        session.scalar(
            select(func.count()).select_from(Analysis).where(Analysis.user_id == user_id)
        )
        or 0
    )
    rows = list(
        session.execute(
            select(Analysis, TargetJob, Resume)
            .join(TargetJob, Analysis.target_job_id == TargetJob.id)
            .join(Resume, Analysis.resume_id == Resume.id)
            .where(Analysis.user_id == user_id)
            .order_by(Analysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return [(a, j, r) for a, j, r in rows], int(total)


def get_analysis_bundle(
    session: Session, user_id: UUID, analysis_id: UUID
) -> tuple[Analysis, TargetJob, JobRequirementRecord, Resume] | None:
    row = session.execute(
        select(Analysis, TargetJob, JobRequirementRecord, Resume)
        .join(TargetJob, Analysis.target_job_id == TargetJob.id)
        .join(JobRequirementRecord, Analysis.job_requirements_id == JobRequirementRecord.id)
        .join(Resume, Analysis.resume_id == Resume.id)
        .where(Analysis.id == analysis_id, Analysis.user_id == user_id)
    ).first()
    if row is None:
        return None
    return row[0], row[1], row[2], row[3]


def delete_analysis(session: Session, user_id: UUID, analysis_id: UUID) -> bool:
    analysis = session.scalar(
        select(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user_id)
    )
    if analysis is None:
        return False
    session.delete(analysis)
    session.flush()
    return True
