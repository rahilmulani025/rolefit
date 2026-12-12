from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.core.errors import ApiError
from app.repositories import analyses as analysis_repo
from app.schemas.job_analysis import (
    AnalysisCreateRequest,
    AnalysisDeleteResponse,
    AnalysisListResponse,
    AnalysisResponse,
    AnalysisSummaryItem,
)
from app.services.analysis_service import _to_response, reanalyze_existing, run_job_analysis

router = APIRouter(prefix="/analyses", tags=["analyses"])


class ReanalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_external_ai: bool = False
    allow_fallback: bool = False


def _set_private_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


def _require_factory(request: Request):
    factory = request.app.state.database_sessions
    if factory is None:
        raise ApiError(503, "database_unconfigured", "Database storage is not configured.")
    return factory


@router.post("", status_code=201)
def create_analysis(
    body: AnalysisCreateRequest,
    request: Request,
    response: Response,
    user: CurrentUser,
) -> AnalysisResponse:
    _set_private_headers(response)
    return run_job_analysis(
        settings=request.app.state.settings,
        session_factory=_require_factory(request),
        user=user,
        resume_id=body.resume_id,
        role_title=body.role_title,
        company_name=body.company_name,
        location=body.location,
        job_description=body.job_description,
        consent_external_ai=body.consent_external_ai,
        allow_fallback=body.allow_fallback,
        force_reanalyze=False,
    )


@router.get("")
def list_analyses(
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> AnalysisListResponse:
    _set_private_headers(response)
    rows, total = analysis_repo.list_analyses(session, user.id, limit=limit, offset=offset)
    items = [
        AnalysisSummaryItem(
            id=a.id,
            resume_id=a.resume_id,
            resume_display_name=r.display_name,
            role_title=j.role_title,
            company_name=j.company_name,
            analysis_status=a.analysis_status,  # type: ignore[arg-type]
            overall_score=a.overall_score,
            interpretation=a.interpretation,
            created_at=a.created_at,
        )
        for a, j, r in rows
    ]
    return AnalysisListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{analysis_id}")
def get_analysis(
    analysis_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> AnalysisResponse:
    _set_private_headers(response)
    bundle = analysis_repo.get_analysis_bundle(session, user.id, analysis_id)
    if bundle is None:
        raise ApiError(404, "analysis_not_found", "Analysis not found.")
    return _to_response(*bundle)


@router.delete("/{analysis_id}")
def delete_analysis(
    analysis_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> AnalysisDeleteResponse:
    _set_private_headers(response)
    deleted = analysis_repo.delete_analysis(session, user.id, analysis_id)
    if not deleted:
        raise ApiError(404, "analysis_not_found", "Analysis not found.")
    return AnalysisDeleteResponse(id=analysis_id, deleted=True)


@router.post("/{analysis_id}/reanalyze")
def reanalyze(
    analysis_id: UUID,
    body: ReanalyzeRequest,
    request: Request,
    response: Response,
    user: CurrentUser,
) -> AnalysisResponse:
    _set_private_headers(response)
    return reanalyze_existing(
        settings=request.app.state.settings,
        session_factory=_require_factory(request),
        user=user,
        analysis_id=analysis_id,
        consent_external_ai=body.consent_external_ai,
        allow_fallback=body.allow_fallback,
    )
