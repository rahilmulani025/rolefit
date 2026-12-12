from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.core.settings import Settings, get_settings
from app.schemas.optimization import (
    OptimizationDraftResponse,
    OptimizationGenerateRequest,
    OptimizationSessionListResponse,
    OptimizationSessionResponse,
    RecommendationRegenerateRequest,
    RecommendationReviewRequest,
    ResumeVersionListResponse,
    ResumeVersionResponse,
    SaveResumeVersionRequest,
    ScoreComparisonResponse,
)
from app.services import optimization_service

router = APIRouter(tags=["optimizations"])


@router.post(
    "/analyses/{analysis_id}/optimizations",
    response_model=OptimizationSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_optimization_endpoint(
    analysis_id: UUID,
    payload: OptimizationGenerateRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> OptimizationSessionResponse:
    return optimization_service.generate_optimization_session(
        session,
        user_id=current_user.id,
        analysis_id=analysis_id,
        payload=payload,
        settings=settings,
    )


@router.get("/optimizations", response_model=OptimizationSessionListResponse)
def list_optimizations_endpoint(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> OptimizationSessionListResponse:
    return optimization_service.list_user_optimizations(
        session,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )


@router.get("/optimizations/{optimization_id}", response_model=OptimizationSessionResponse)
def get_optimization_endpoint(
    optimization_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> OptimizationSessionResponse:
    return optimization_service.get_optimization_detail(
        session,
        user_id=current_user.id,
        optimization_id=optimization_id,
    )


@router.patch(
    "/optimizations/{optimization_id}/recommendations/{rec_id}",
    response_model=OptimizationSessionResponse,
)
def review_recommendation_endpoint(
    optimization_id: UUID,
    rec_id: UUID,
    payload: RecommendationReviewRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> OptimizationSessionResponse:
    return optimization_service.review_recommendation(
        session,
        user_id=current_user.id,
        optimization_id=optimization_id,
        rec_id=rec_id,
        payload=payload,
    )


@router.post(
    "/optimizations/{optimization_id}/recommendations/{rec_id}/regenerate",
    response_model=OptimizationSessionResponse,
)
def regenerate_recommendation_endpoint(
    optimization_id: UUID,
    rec_id: UUID,
    payload: RecommendationRegenerateRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> OptimizationSessionResponse:
    return optimization_service.regenerate_recommendation(
        session,
        user_id=current_user.id,
        optimization_id=optimization_id,
        rec_id=rec_id,
        payload=payload,
        settings=settings,
    )


@router.get("/optimizations/{optimization_id}/draft", response_model=OptimizationDraftResponse)
def get_optimization_draft_endpoint(
    optimization_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> OptimizationDraftResponse:
    return optimization_service.get_optimization_draft(
        session,
        user_id=current_user.id,
        optimization_id=optimization_id,
    )


@router.post("/optimizations/{optimization_id}/compare", response_model=ScoreComparisonResponse)
def compare_optimization_endpoint(
    optimization_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ScoreComparisonResponse:
    return optimization_service.compare_optimization_scores(
        session,
        user_id=current_user.id,
        optimization_id=optimization_id,
        settings=settings,
    )


@router.post(
    "/optimizations/{optimization_id}/save-version",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_resume_version_endpoint(
    optimization_id: UUID,
    payload: SaveResumeVersionRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ResumeVersionResponse:
    return optimization_service.save_resume_version(
        session,
        user_id=current_user.id,
        optimization_id=optimization_id,
        payload=payload,
    )


@router.get("/resume-versions", response_model=ResumeVersionListResponse)
def list_resume_versions_endpoint(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResumeVersionListResponse:
    return optimization_service.list_user_resume_versions(
        session,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )


@router.get("/resume-versions/{version_id}", response_model=ResumeVersionResponse)
def get_resume_version_endpoint(
    version_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> ResumeVersionResponse:
    return optimization_service.get_resume_version_detail(
        session,
        user_id=current_user.id,
        version_id=version_id,
    )


@router.delete(
    "/resume-versions/{version_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_resume_version_endpoint(
    version_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    optimization_service.delete_resume_version(
        session,
        user_id=current_user.id,
        version_id=version_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
