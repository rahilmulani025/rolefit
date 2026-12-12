from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.resume import Resume, ResumeExtraction
from app.services.resume_parser import ProcessedResume, ValidatedUpload


def get_resume_by_checksum(session: Session, user_id: UUID, checksum: str) -> Resume | None:
    return session.scalar(
        select(Resume).where(Resume.user_id == user_id, Resume.checksum == checksum)
    )


def create_resume_with_extraction(
    session: Session,
    *,
    resume_id: UUID,
    user_id: UUID,
    storage_path: str,
    upload: ValidatedUpload,
    display_name: str,
    processed: ProcessedResume,
) -> tuple[Resume, ResumeExtraction]:
    resume = Resume(
        id=resume_id,
        user_id=user_id,
        original_filename=upload.original_filename,
        display_name=display_name,
        storage_path=storage_path,
        content_type=upload.content_type,
        file_size=upload.file_size,
        checksum=upload.checksum,
        processing_status=processed.processing_status,
        processing_error=None,
    )
    extraction = ResumeExtraction(
        id=uuid4(),
        resume_id=resume_id,
        user_id=user_id,
        extraction_method=processed.extraction_method,
        parser_version=processed.parser_version,
        raw_text=processed.raw_text,
        normalized_text=processed.normalized_text,
        detected_sections=[section.model_dump() for section in processed.detected_sections],
        extraction_metadata=processed.metadata.model_dump(),
        warnings=[warning.model_dump() for warning in processed.warnings],
    )
    session.add(resume)
    session.flush()
    session.add(extraction)
    session.flush()
    session.refresh(resume)
    session.refresh(extraction)
    return resume, extraction


def list_resumes(
    session: Session, user_id: UUID, *, limit: int = 20, offset: int = 0
) -> tuple[list[Resume], int]:
    total = (
        session.scalar(select(func.count()).select_from(Resume).where(Resume.user_id == user_id))
        or 0
    )
    rows = list(
        session.scalars(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return rows, int(total)


def get_resume_for_user(session: Session, user_id: UUID, resume_id: UUID) -> Resume | None:
    return session.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))


def get_extraction_for_user(
    session: Session, user_id: UUID, resume_id: UUID
) -> tuple[Resume, ResumeExtraction] | None:
    resume = get_resume_for_user(session, user_id, resume_id)
    if resume is None:
        return None
    extraction = session.scalar(
        select(ResumeExtraction).where(
            ResumeExtraction.resume_id == resume_id,
            ResumeExtraction.user_id == user_id,
        )
    )
    if extraction is None:
        return None
    return resume, extraction


def rename_resume(
    session: Session, user_id: UUID, resume_id: UUID, display_name: str
) -> Resume | None:
    resume = get_resume_for_user(session, user_id, resume_id)
    if resume is None:
        return None
    resume.display_name = display_name
    session.flush()
    session.refresh(resume)
    return resume


def delete_resume(session: Session, user_id: UUID, resume_id: UUID) -> Resume | None:
    resume = get_resume_for_user(session, user_id, resume_id)
    if resume is None:
        return None
    session.delete(resume)
    session.flush()
    return resume
