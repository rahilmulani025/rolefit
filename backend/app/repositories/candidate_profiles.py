from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.schemas.candidate_profile import CandidateProfileData
from app.models.candidate_profile import AIUsageLog, CandidateProfile


def get_candidate_profile_by_resume(
    session: Session, user_id: UUID, resume_id: UUID
) -> CandidateProfile | None:
    return session.scalar(
        select(CandidateProfile).where(
            CandidateProfile.user_id == user_id,
            CandidateProfile.resume_id == resume_id,
        )
    )


def get_candidate_profile_by_id(
    session: Session, user_id: UUID, profile_id: UUID
) -> CandidateProfile | None:
    return session.scalar(
        select(CandidateProfile).where(
            CandidateProfile.id == profile_id,
            CandidateProfile.user_id == user_id,
        )
    )


def upsert_generated_candidate_profile(
    session: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    profile_data: CandidateProfileData,
    generation_status: str,
    provider: str,
    model: str,
    prompt_version: str,
    source_checksum: str,
) -> CandidateProfile:
    payload = profile_data.model_dump(mode="json")
    existing = get_candidate_profile_by_resume(session, user_id, resume_id)

    if existing is None:
        record = CandidateProfile(
            id=uuid4(),
            user_id=user_id,
            resume_id=resume_id,
            schema_version=profile_data.schema_version,
            profile_data=payload,
            original_ai_profile_data=payload,
            pending_ai_profile_data=None,
            review_status="needs_review",
            generation_status=generation_status,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
            source_checksum=source_checksum,
            confirmed_at=None,
        )
        session.add(record)
        session.flush()
        session.refresh(record)
        return record

    if existing.review_status in {"corrected", "confirmed"}:
        # Preserve user-reviewed data until the candidate explicitly accepts regeneration.
        existing.pending_ai_profile_data = payload
        existing.generation_status = generation_status
        existing.provider = provider
        existing.model = model
        existing.prompt_version = prompt_version
        existing.source_checksum = source_checksum
    else:
        existing.schema_version = profile_data.schema_version
        existing.profile_data = payload
        existing.original_ai_profile_data = payload
        existing.pending_ai_profile_data = None
        existing.review_status = "needs_review"
        existing.generation_status = generation_status
        existing.provider = provider
        existing.model = model
        existing.prompt_version = prompt_version
        existing.source_checksum = source_checksum
        existing.confirmed_at = None

    session.flush()
    session.refresh(existing)
    return existing


def update_candidate_profile_data(
    session: Session,
    user_id: UUID,
    profile_id: UUID,
    profile_data: CandidateProfileData,
) -> CandidateProfile | None:
    record = get_candidate_profile_by_id(session, user_id, profile_id)
    if record is None:
        return None
    record.profile_data = profile_data.model_dump(mode="json")
    record.review_status = "corrected"
    record.confirmed_at = None
    session.flush()
    session.refresh(record)
    return record


def confirm_candidate_profile(
    session: Session, user_id: UUID, profile_id: UUID
) -> CandidateProfile | None:
    record = get_candidate_profile_by_id(session, user_id, profile_id)
    if record is None:
        return None
    record.review_status = "confirmed"
    record.confirmed_at = datetime.now(UTC)
    session.flush()
    session.refresh(record)
    return record


def accept_pending_regeneration(
    session: Session, user_id: UUID, profile_id: UUID
) -> CandidateProfile | None:
    record = get_candidate_profile_by_id(session, user_id, profile_id)
    if record is None or record.pending_ai_profile_data is None:
        return None
    record.profile_data = record.pending_ai_profile_data
    record.original_ai_profile_data = record.pending_ai_profile_data
    record.pending_ai_profile_data = None
    record.review_status = "needs_review"
    record.confirmed_at = None
    session.flush()
    session.refresh(record)
    return record


def record_ai_usage_log(
    session: Session,
    *,
    user_id: UUID,
    operation_type: str,
    provider: str,
    model: str,
    prompt_version: str,
    request_status: str,
    input_tokens: int | None,
    output_tokens: int | None,
    latency_ms: int,
    retry_count: int,
    error_category: str | None = None,
) -> AIUsageLog:
    log_entry = AIUsageLog(
        id=uuid4(),
        user_id=user_id,
        operation_type=operation_type,
        provider=provider,
        model=model,
        prompt_version=prompt_version,
        request_status=request_status,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
        retry_count=retry_count,
        error_category=error_category,
    )
    session.add(log_entry)
    session.flush()
    return log_entry
