from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.security import HTTPAuthorizationCredentials

from app.core.auth import CurrentUser, bearer
from app.core.database import DatabaseSession
from app.core.errors import ApiError
from app.core.logging import logger
from app.models.resume import MAX_RESUME_BYTES
from app.repositories import resumes as resume_repo
from app.schemas.resume import (
    DetectedSection,
    ExtractionMetadata,
    ExtractionWarning,
    ResumeDeleteResponse,
    ResumeDownloadResponse,
    ResumeExtractionResponse,
    ResumeListResponse,
    ResumeResponse,
    ResumeUpdate,
)
from app.services import storage
from app.services.pdf_parser import DocumentParseError
from app.services.resume_parser import process_resume_bytes, validate_upload

router = APIRouter(prefix="/resumes", tags=["resumes"])


def _set_private_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


def _bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    return credentials.credentials if credentials is not None else ""


@router.post("", status_code=201)
async def upload_resume(
    request: Request,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
    token: Annotated[str, Depends(_bearer_token)],
    file: Annotated[UploadFile, File()],
    display_name: Annotated[str | None, Form()] = None,
) -> ResumeResponse:
    _set_private_headers(response)
    data = await file.read(MAX_RESUME_BYTES + 1)
    try:
        validated = validate_upload(file.filename, file.content_type, data)
    except DocumentParseError as exc:
        raise ApiError(exc.status_code, exc.code, exc.message) from None

    effective_display_name = validated.display_name
    if display_name is not None:
        cleaned_display = display_name.strip()
        if not cleaned_display or len(cleaned_display) > 150 or "\x00" in cleaned_display:
            raise ApiError(
                422,
                "validation_error",
                "Display name must be between 1 and 150 characters.",
            )
        effective_display_name = cleaned_display

    existing = resume_repo.get_resume_by_checksum(session, user.id, validated.checksum)
    if existing is not None:
        raise ApiError(409, "duplicate_resume", "This resume has already been uploaded.")

    try:
        processed = process_resume_bytes(validated)
    except DocumentParseError as exc:
        raise ApiError(exc.status_code, exc.code, exc.message) from None

    resume_id = uuid4()
    storage_path = f"{user.id}/{resume_id}/original{validated.extension}"
    settings = request.app.state.settings

    storage.upload_resume_object(
        settings,
        token,
        storage_path,
        validated.data,
        validated.content_type,
    )

    try:
        resume, _extraction = resume_repo.create_resume_with_extraction(
            session,
            resume_id=resume_id,
            user_id=user.id,
            storage_path=storage_path,
            upload=validated,
            display_name=effective_display_name,
            processed=processed,
        )
    except Exception:
        try:
            storage.delete_resume_object(settings, token, storage_path)
        except ApiError:
            logger.warning(
                "Compensation delete failed after database error for resume %s",
                resume_id,
            )
        raise

    return ResumeResponse.model_validate(resume)


@router.get("")
def list_resumes(
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResumeListResponse:
    _set_private_headers(response)
    rows, total = resume_repo.list_resumes(session, user.id, limit=limit, offset=offset)
    return ResumeListResponse(
        items=[ResumeResponse.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{resume_id}")
def get_resume(
    resume_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> ResumeResponse:
    _set_private_headers(response)
    resume = resume_repo.get_resume_for_user(session, user.id, resume_id)
    if resume is None:
        raise ApiError(404, "resume_not_found", "Resume not found.")
    return ResumeResponse.model_validate(resume)


@router.get("/{resume_id}/extraction")
def get_resume_extraction(
    resume_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> ResumeExtractionResponse:
    _set_private_headers(response)
    result = resume_repo.get_extraction_for_user(session, user.id, resume_id)
    if result is None:
        raise ApiError(404, "resume_not_found", "Resume extraction not found.")
    resume, extraction = result
    return ResumeExtractionResponse(
        resume_id=resume.id,
        processing_status=resume.processing_status,  # type: ignore[arg-type]
        document_metadata=ExtractionMetadata.model_validate(extraction.extraction_metadata),
        extraction_method=extraction.extraction_method,  # type: ignore[arg-type]
        parser_version=extraction.parser_version,
        raw_text=extraction.raw_text,
        normalized_text=extraction.normalized_text,
        detected_sections=[
            DetectedSection.model_validate(item) for item in extraction.detected_sections
        ],
        warnings=[ExtractionWarning.model_validate(item) for item in extraction.warnings],
        created_at=extraction.created_at,
        updated_at=extraction.updated_at,
    )


@router.get("/{resume_id}/download")
def download_resume(
    resume_id: UUID,
    request: Request,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
    token: Annotated[str, Depends(_bearer_token)],
) -> ResumeDownloadResponse:
    _set_private_headers(response)
    resume = resume_repo.get_resume_for_user(session, user.id, resume_id)
    if resume is None:
        raise ApiError(404, "resume_not_found", "Resume not found.")
    signed_url = storage.create_signed_download_url(
        request.app.state.settings,
        token,
        resume.storage_path,
        expires_in=storage.DEFAULT_SIGNED_URL_TTL,
    )
    return ResumeDownloadResponse(
        resume_id=resume.id,
        filename=resume.original_filename,
        content_type=resume.content_type,
        signed_url=signed_url,
        expires_in=storage.DEFAULT_SIGNED_URL_TTL,
    )


@router.patch("/{resume_id}")
def rename_resume(
    resume_id: UUID,
    patch: ResumeUpdate,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> ResumeResponse:
    _set_private_headers(response)
    resume = resume_repo.rename_resume(session, user.id, resume_id, patch.display_name)
    if resume is None:
        raise ApiError(404, "resume_not_found", "Resume not found.")
    return ResumeResponse.model_validate(resume)


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: UUID,
    request: Request,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
    token: Annotated[str, Depends(_bearer_token)],
) -> ResumeDeleteResponse:
    _set_private_headers(response)
    resume = resume_repo.get_resume_for_user(session, user.id, resume_id)
    if resume is None:
        raise ApiError(404, "resume_not_found", "Resume not found.")

    storage.delete_resume_object(request.app.state.settings, token, resume.storage_path)
    resume_repo.delete_resume(session, user.id, resume_id)
    return ResumeDeleteResponse(id=resume_id, deleted=True)
