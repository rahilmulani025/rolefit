import hashlib
import json
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.schemas.optimization import DEFAULT_SECTION_ORDER, ResumeDocumentData
from app.core.errors import ApiError
from app.repositories import optimizations as opt_repo
from app.repositories import resume_exports as export_repo
from app.schemas.optimization import ResumeVersionResponse
from app.services import optimization_service
from app.services.documents.document_layout import prepare_resume_layout, safe_export_filename
from app.services.documents.document_validator import validate_generated_document
from app.services.documents.docx_renderer import DOCX_RENDERER_VERSION, render_docx_bytes
from app.services.documents.pdf_renderer import PDF_RENDERER_VERSION, render_pdf_bytes
from app.services.documents.readability_assessor import assess_generated_document_readability
from app.services.documents.schemas import (
    DocumentExportRequest,
    FormattingSettings,
    ResumeDesignResponse,
    ResumeDesignUpdateRequest,
    ResumeExportListResponse,
    ResumeExportMetadataResponse,
    ResumeVersionCreateFromBuilderRequest,
    TemplateId,
)
from app.services.documents.template_registry import (
    default_formatting_for_template,
    get_template_metadata,
)


def _compute_export_fingerprint(
    *,
    version_id: UUID,
    template_id: str,
    formatting: FormattingSettings,
    section_order: list[str],
    doc: ResumeDocumentData,
) -> str:
    payload = {
        "version_id": str(version_id),
        "template_id": template_id,
        "formatting": formatting.model_dump(mode="json"),
        "section_order": section_order,
        "doc": doc.model_dump(mode="json"),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_or_default_design(
    session: Session,
    *,
    user_id: UUID,
    version_id: UUID,
) -> ResumeDesignResponse:
    found = opt_repo.get_resume_version_for_user(session, user_id, version_id)
    if found is None:
        raise ApiError(404, "resume_version_not_found", "Saved resume version was not found.")
    version, _resume, _target_job = found
    design = export_repo.get_design_for_version(session, user_id, version_id)
    if design is None:
        template_id: TemplateId = "modern"
        meta = get_template_metadata(template_id)
        formatting = default_formatting_for_template(template_id)
        doc_data = ResumeDocumentData.model_validate(version.document_data)
        design = export_repo.upsert_design_for_version(
            session,
            user_id=user_id,
            resume_version_id=version_id,
            template_id=template_id,
            template_version=meta.template_version,
            formatting_settings=formatting.model_dump(mode="json"),
            section_order=doc_data.section_order or list(DEFAULT_SECTION_ORDER),
        )
        response = ResumeDesignResponse(
            id=design.id,
            resume_version_id=design.resume_version_id,
            template_id=template_id,
            template_version=design.template_version,
            formatting_settings=formatting,
            section_order=list(design.section_order),
            revision=design.revision,
            created_at=design.created_at,
            updated_at=design.updated_at,
        )
        session.commit()
        return response

    return ResumeDesignResponse(
        id=design.id,
        resume_version_id=design.resume_version_id,
        template_id=design.template_id,  # type: ignore[arg-type]
        template_version=design.template_version,
        formatting_settings=FormattingSettings.model_validate(design.formatting_settings),
        section_order=list(design.section_order),
        revision=design.revision,
        created_at=design.created_at,
        updated_at=design.updated_at,
    )


def update_design(
    session: Session,
    *,
    user_id: UUID,
    version_id: UUID,
    payload: ResumeDesignUpdateRequest,
) -> ResumeDesignResponse:
    found = opt_repo.get_resume_version_for_user(session, user_id, version_id)
    if found is None:
        raise ApiError(404, "resume_version_not_found", "Saved resume version was not found.")

    existing = export_repo.get_design_for_version(session, user_id, version_id)
    if (
        existing is not None
        and payload.expected_revision is not None
        and payload.expected_revision != existing.revision
    ):
        raise ApiError(
            409,
            "design_revision_conflict",
            "Design configuration was modified elsewhere. Refresh to load latest settings.",
        )

    meta = get_template_metadata(payload.template_id)
    design = export_repo.upsert_design_for_version(
        session,
        user_id=user_id,
        resume_version_id=version_id,
        template_id=payload.template_id,
        template_version=meta.template_version,
        formatting_settings=payload.formatting_settings.model_dump(mode="json"),
        section_order=payload.section_order,
    )
    response = ResumeDesignResponse(
        id=design.id,
        resume_version_id=design.resume_version_id,
        template_id=payload.template_id,
        template_version=design.template_version,
        formatting_settings=payload.formatting_settings,
        section_order=list(design.section_order),
        revision=design.revision,
        created_at=design.created_at,
        updated_at=design.updated_at,
    )
    session.commit()
    return response


def save_new_version_from_builder(
    session: Session,
    *,
    user_id: UUID,
    source_version_id: UUID,
    payload: ResumeVersionCreateFromBuilderRequest,
) -> ResumeVersionResponse:
    found = opt_repo.get_resume_version_for_user(session, user_id, source_version_id)
    if found is None:
        raise ApiError(404, "resume_version_not_found", "Source resume version was not found.")
    source_version, resume, target_job = found

    next_num = opt_repo.next_resume_version_number(session, user_id, source_version.resume_id)
    new_version = opt_repo.create_resume_version(
        session,
        user_id=user_id,
        resume_id=source_version.resume_id,
        optimization_session_id=source_version.optimization_session_id,
        analysis_id=source_version.analysis_id,
        version_name=payload.version_name,
        version_number=next_num,
        document_data=payload.document_data.model_dump(mode="json"),
        schema_version=payload.document_data.schema_version,
        score_snapshot=source_version.score_snapshot,
        accepted_recommendation_ids=list(source_version.accepted_recommendation_ids or []),
    )
    response = optimization_service._serialize_version(  # noqa: SLF001
        new_version, resume=resume, target_job=target_job
    )
    session.commit()
    return response


def generate_document_binary(
    session: Session,
    *,
    user_id: UUID,
    version_id: UUID,
    payload: DocumentExportRequest,
    persist_export: bool,
) -> tuple[bytes, str, str, ResumeExportMetadataResponse | None]:
    found = opt_repo.get_resume_version_for_user(session, user_id, version_id)
    if found is None:
        raise ApiError(404, "resume_version_not_found", "Saved resume version was not found.")
    version, _resume, target_job = found

    design = export_repo.get_design_for_version(session, user_id, version_id)
    template_id: TemplateId = (
        payload.template_id
        or (design.template_id if design else None)  # type: ignore[assignment]
        or "modern"
    )
    meta = get_template_metadata(template_id)
    formatting = (
        payload.formatting_settings
        or (FormattingSettings.model_validate(design.formatting_settings) if design else None)
        or default_formatting_for_template(template_id)
    )
    doc_data = payload.document_data_override or ResumeDocumentData.model_validate(
        version.document_data
    )
    section_order = (
        payload.section_order
        or (list(design.section_order) if design else None)
        or doc_data.section_order
        or meta.recommended_section_order
    )

    layout = prepare_resume_layout(
        doc=doc_data,
        template_id=template_id,
        formatting=formatting,
        section_order=section_order,
    )

    if payload.output_format == "pdf":
        binary, render_warnings = render_pdf_bytes(layout=layout, formatting=formatting)
        renderer_version = PDF_RENDERER_VERSION
        mime_type = "application/pdf"
    else:
        binary, render_warnings = render_docx_bytes(layout=layout, formatting=formatting)
        renderer_version = DOCX_RENDERER_VERSION
        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    parsed_doc = validate_generated_document(
        data=binary,
        output_format=payload.output_format,
        layout=layout,
        initial_warnings=render_warnings,
    )
    if not parsed_doc.validation.valid:
        raise ApiError(
            422,
            "export_validation_failed",
            "Generated document failed validation: " + "; ".join(parsed_doc.validation.errors),
        )

    readability = assess_generated_document_readability(
        parsed_doc=parsed_doc,
        output_format=payload.output_format,
    )

    filename = safe_export_filename(
        layout.candidate_name,
        target_job.role_title if target_job else version.version_name,
        payload.output_format,
    )

    export_meta: ResumeExportMetadataResponse | None = None
    if persist_export:
        checksum = hashlib.sha256(binary).hexdigest()
        fingerprint = _compute_export_fingerprint(
            version_id=version.id,
            template_id=template_id,
            formatting=formatting,
            section_order=section_order,
            doc=doc_data,
        )
        record = export_repo.create_export_record(
            session,
            user_id=user_id,
            resume_version_id=version.id,
            resume_design_id=design.id if design else None,
            template_id=template_id,
            template_version=meta.template_version,
            output_format=payload.output_format,
            renderer_version=renderer_version,
            source_fingerprint=fingerprint,
            file_checksum=checksum,
            file_size=len(binary),
            page_count=parsed_doc.validation.page_count,
            validation_status="valid_with_warnings" if parsed_doc.validation.warnings else "valid",
            validation_result=parsed_doc.validation.model_dump(mode="json"),
            readability_report=readability.model_dump(mode="json"),
        )
        export_meta = ResumeExportMetadataResponse(
            id=record.id,
            resume_version_id=record.resume_version_id,
            resume_design_id=record.resume_design_id,
            template_id=template_id,
            template_version=record.template_version,
            output_format=payload.output_format,
            renderer_version=record.renderer_version,
            file_checksum=record.file_checksum,
            file_size=record.file_size,
            page_count=record.page_count,
            validation_status=record.validation_status,
            validation_result=parsed_doc.validation,
            readability_report=readability,
            created_at=record.created_at,
        )
        session.commit()

    return binary, mime_type, filename, export_meta


def list_version_exports(
    session: Session,
    *,
    user_id: UUID,
    version_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> ResumeExportListResponse:
    found = opt_repo.get_resume_version_for_user(session, user_id, version_id)
    if found is None:
        raise ApiError(404, "resume_version_not_found", "Saved resume version was not found.")
    rows, total = export_repo.list_exports_for_version(
        session, user_id, version_id, limit=limit, offset=offset
    )
    items = [
        ResumeExportMetadataResponse(
            id=row.id,
            resume_version_id=row.resume_version_id,
            resume_design_id=row.resume_design_id,
            template_id=row.template_id,  # type: ignore[arg-type]
            template_version=row.template_version,
            output_format=row.output_format,  # type: ignore[arg-type]
            renderer_version=row.renderer_version,
            file_checksum=row.file_checksum,
            file_size=row.file_size,
            page_count=row.page_count,
            validation_status=row.validation_status,
            validation_result=row.validation_result,
            readability_report=row.readability_report,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return ResumeExportListResponse(items=items, total=total)
