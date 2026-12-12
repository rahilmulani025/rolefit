import json
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.schemas.optimization import ResumeVersionResponse
from app.services.documents import export_service
from app.services.documents.schemas import (
    DocumentExportRequest,
    ResumeDesignResponse,
    ResumeDesignUpdateRequest,
    ResumeExportListResponse,
    ResumeVersionCreateFromBuilderRequest,
    TemplateListResponse,
)
from app.services.documents.template_registry import list_templates

router = APIRouter(tags=["resume-builder"])


@router.get("/resume-templates", response_model=TemplateListResponse)
def list_resume_templates_endpoint() -> TemplateListResponse:
    return TemplateListResponse(items=list_templates())


@router.get(
    "/resume-versions/{version_id}/design",
    response_model=ResumeDesignResponse,
)
def get_resume_design_endpoint(
    version_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ResumeDesignResponse:
    return export_service.get_or_default_design(
        session,
        user_id=current_user.id,
        version_id=version_id,
    )


@router.put(
    "/resume-versions/{version_id}/design",
    response_model=ResumeDesignResponse,
)
def update_resume_design_endpoint(
    version_id: UUID,
    payload: ResumeDesignUpdateRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ResumeDesignResponse:
    return export_service.update_design(
        session,
        user_id=current_user.id,
        version_id=version_id,
        payload=payload,
    )


@router.post(
    "/resume-versions/{version_id}/clone-version",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_builder_version_endpoint(
    version_id: UUID,
    payload: ResumeVersionCreateFromBuilderRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ResumeVersionResponse:
    return export_service.save_new_version_from_builder(
        session,
        user_id=current_user.id,
        source_version_id=version_id,
        payload=payload,
    )


@router.post("/resume-versions/{version_id}/preview")
def preview_resume_pdf_endpoint(
    version_id: UUID,
    payload: DocumentExportRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    forced_pdf = payload.model_copy(update={"output_format": "pdf"})
    binary, mime_type, filename, _meta = export_service.generate_document_binary(
        session,
        user_id=current_user.id,
        version_id=version_id,
        payload=forced_pdf,
        persist_export=False,
    )
    return Response(
        content=binary,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/resume-versions/{version_id}/exports")
def export_resume_document_endpoint(
    version_id: UUID,
    payload: DocumentExportRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    binary, mime_type, filename, export_meta = export_service.generate_document_binary(
        session,
        user_id=current_user.id,
        version_id=version_id,
        payload=payload,
        persist_export=True,
    )
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "private, no-store",
        "X-RoleFit-Export-Filename": filename,
    }
    if export_meta is not None:
        headers["X-RoleFit-Export-Id"] = str(export_meta.id)
        headers["X-RoleFit-Readability-Score"] = str(
            export_meta.readability_report.ats_readability_score
        )
        headers["X-RoleFit-Validation-Status"] = export_meta.validation_status
        if export_meta.page_count is not None:
            headers["X-RoleFit-Page-Count"] = str(export_meta.page_count)
        headers["X-RoleFit-Readability-Report"] = json.dumps(
            export_meta.readability_report.model_dump(mode="json")
        )
    return Response(
        content=binary,
        media_type=mime_type,
        headers=headers,
    )


@router.get(
    "/resume-versions/{version_id}/exports",
    response_model=ResumeExportListResponse,
)
def list_resume_exports_endpoint(
    version_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResumeExportListResponse:
    return export_service.list_version_exports(
        session,
        user_id=current_user.id,
        version_id=version_id,
        limit=limit,
        offset=offset,
    )
