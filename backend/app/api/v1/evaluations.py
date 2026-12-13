from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.core.settings import Settings, get_settings
from app.schemas.evaluation import (
    AnswerEvaluationResponse,
    EvaluationCreateRequest,
    EvaluationRetryRequest,
    EvaluationRunResponse,
    PerformanceOverviewResponse,
    PerformanceReportListResponse,
    PerformanceReportResponse,
)
from app.services.interview import evaluation_service

router = APIRouter(tags=["evaluations"])


@router.post(
    "/interview-sessions/{session_id}/evaluations",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_interview_evaluation_endpoint(
    session_id: UUID,
    payload: EvaluationCreateRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> EvaluationRunResponse:
    return evaluation_service.start_or_get_evaluation(
        session,
        user_id=current_user.id,
        session_id=session_id,
        payload=payload,
        settings=settings,
    )


@router.get(
    "/interview-sessions/{session_id}/evaluations",
    response_model=EvaluationRunResponse | None,
)
def get_session_latest_evaluation_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> EvaluationRunResponse | None:
    response.headers["Cache-Control"] = "private, no-store"
    return evaluation_service.get_latest_evaluation_for_session(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.get(
    "/interview-evaluations/{evaluation_id}",
    response_model=EvaluationRunResponse,
)
def get_evaluation_run_endpoint(
    evaluation_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> EvaluationRunResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return evaluation_service.get_evaluation_run_detail(
        session,
        user_id=current_user.id,
        evaluation_id=evaluation_id,
    )


@router.post(
    "/interview-evaluations/{evaluation_id}/retry",
    response_model=EvaluationRunResponse,
)
def retry_evaluation_run_endpoint(
    evaluation_id: UUID,
    payload: EvaluationRetryRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> EvaluationRunResponse:
    return evaluation_service.retry_evaluation_run(
        session,
        user_id=current_user.id,
        evaluation_id=evaluation_id,
        payload=payload,
        settings=settings,
    )


@router.get(
    "/interview-evaluations/{evaluation_id}/answers",
    response_model=list[AnswerEvaluationResponse],
)
def get_evaluation_answers_endpoint(
    evaluation_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> list[AnswerEvaluationResponse]:
    response.headers["Cache-Control"] = "private, no-store"
    detail = evaluation_service.get_evaluation_run_detail(
        session,
        user_id=current_user.id,
        evaluation_id=evaluation_id,
    )
    return detail.report.answers if detail.report else []


@router.get(
    "/interview-evaluations/{evaluation_id}/report",
    response_model=PerformanceReportResponse,
)
def get_evaluation_report_endpoint(
    evaluation_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> PerformanceReportResponse:
    response.headers["Cache-Control"] = "private, no-store"
    detail = evaluation_service.get_evaluation_run_detail(
        session,
        user_id=current_user.id,
        evaluation_id=evaluation_id,
    )
    assert detail.report is not None
    return detail.report


@router.get("/performance/reports", response_model=PerformanceReportListResponse)
def list_performance_reports_endpoint(
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    role: str | None = Query(default=None),
    interview_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
) -> PerformanceReportListResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return evaluation_service.list_performance_reports(
        session,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        role_filter=role,
        interview_type=interview_type,
        difficulty=difficulty,
    )


@router.get("/performance/reports/{report_id}", response_model=PerformanceReportResponse)
def get_performance_report_endpoint(
    report_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> PerformanceReportResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return evaluation_service.get_performance_report_by_id(
        session,
        user_id=current_user.id,
        report_id=report_id,
    )


@router.get("/performance/overview", response_model=PerformanceOverviewResponse)
def get_performance_overview_endpoint(
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> PerformanceOverviewResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return evaluation_service.get_performance_overview(
        session,
        user_id=current_user.id,
    )
