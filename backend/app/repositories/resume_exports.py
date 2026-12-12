from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.resume_export import ResumeDesign, ResumeExport


def get_design_for_version(
    session: Session,
    user_id: UUID,
    resume_version_id: UUID,
) -> ResumeDesign | None:
    stmt = select(ResumeDesign).where(
        ResumeDesign.user_id == user_id,
        ResumeDesign.resume_version_id == resume_version_id,
    )
    return session.scalar(stmt)


def upsert_design_for_version(
    session: Session,
    *,
    user_id: UUID,
    resume_version_id: UUID,
    template_id: str,
    template_version: str,
    formatting_settings: dict,
    section_order: list[str],
) -> ResumeDesign:
    existing = get_design_for_version(session, user_id, resume_version_id)
    if existing is None:
        design = ResumeDesign(
            user_id=user_id,
            resume_version_id=resume_version_id,
            template_id=template_id,
            template_version=template_version,
            formatting_settings=formatting_settings,
            section_order=section_order,
            revision=1,
        )
        session.add(design)
        session.flush()
        return design

    existing.template_id = template_id
    existing.template_version = template_version
    existing.formatting_settings = formatting_settings
    existing.section_order = section_order
    existing.revision += 1
    session.flush()
    return existing


def create_export_record(
    session: Session,
    *,
    user_id: UUID,
    resume_version_id: UUID,
    resume_design_id: UUID | None,
    template_id: str,
    template_version: str,
    output_format: str,
    renderer_version: str,
    source_fingerprint: str,
    file_checksum: str,
    file_size: int,
    page_count: int | None,
    validation_status: str,
    validation_result: dict,
    readability_report: dict,
) -> ResumeExport:
    record = ResumeExport(
        user_id=user_id,
        resume_version_id=resume_version_id,
        resume_design_id=resume_design_id,
        template_id=template_id,
        template_version=template_version,
        output_format=output_format,
        renderer_version=renderer_version,
        source_fingerprint=source_fingerprint,
        file_checksum=file_checksum,
        file_size=file_size,
        page_count=page_count,
        validation_status=validation_status,
        validation_result=validation_result,
        readability_report=readability_report,
    )
    session.add(record)
    session.flush()
    return record


def list_exports_for_version(
    session: Session,
    user_id: UUID,
    resume_version_id: UUID,
    *,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[ResumeExport], int]:
    total = int(
        session.scalar(
            select(func.count())
            .select_from(ResumeExport)
            .where(
                ResumeExport.user_id == user_id,
                ResumeExport.resume_version_id == resume_version_id,
            )
        )
        or 0
    )
    stmt = (
        select(ResumeExport)
        .where(
            ResumeExport.user_id == user_id,
            ResumeExport.resume_version_id == resume_version_id,
        )
        .order_by(ResumeExport.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt).all()), total
