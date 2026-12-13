from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.ai.schemas.interview import InterviewConfiguration
from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.core.settings import Settings, get_settings
from app.schemas.interview import (
    InterviewAnswerSaveRequest,
    InterviewAnswerSubmitRequest,
    InterviewCompleteRequest,
    InterviewCompletionSummaryResponse,
    InterviewFollowupRequest,
    InterviewSessionDetailResponse,
    InterviewSessionListResponse,
    PublicInterviewQuestionResponse,
)
from app.services.interview import answer_service, session_service

router = APIRouter(tags=["interviews"])


@router.post(
    "/interview-sessions",
    response_model=InterviewSessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_interview_session_endpoint(
    payload: InterviewConfiguration,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> InterviewSessionDetailResponse:
    return session_service.create_interview_session(
        session,
        user_id=current_user.id,
        config=payload,
        settings=settings,
    )


@router.get("/interview-sessions", response_model=InterviewSessionListResponse)
def list_interview_sessions_endpoint(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status_filter: str | None = Query(default=None, alias="status"),
) -> InterviewSessionListResponse:
    return session_service.list_user_sessions(
        session,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        status_filter=status_filter,
    )


@router.get("/interview-sessions/{session_id}", response_model=InterviewSessionDetailResponse)
def get_interview_session_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> InterviewSessionDetailResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return session_service.get_session_detail(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.get(
    "/interview-sessions/{session_id}/questions",
    response_model=list[PublicInterviewQuestionResponse],
)
def list_interview_questions_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> list[PublicInterviewQuestionResponse]:
    response.headers["Cache-Control"] = "private, no-store"
    detail = session_service.get_session_detail(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )
    return detail.questions


@router.post(
    "/interview-sessions/{session_id}/start",
    response_model=InterviewSessionDetailResponse,
)
def start_interview_session_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InterviewSessionDetailResponse:
    return session_service.start_session(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.post(
    "/interview-sessions/{session_id}/pause",
    response_model=InterviewSessionDetailResponse,
)
def pause_interview_session_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InterviewSessionDetailResponse:
    return session_service.pause_session(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.post(
    "/interview-sessions/{session_id}/resume",
    response_model=InterviewSessionDetailResponse,
)
def resume_interview_session_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InterviewSessionDetailResponse:
    return session_service.resume_session(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.put(
    "/interview-sessions/{session_id}/questions/{question_id}/answer",
    response_model=InterviewSessionDetailResponse,
)
def save_answer_draft_endpoint(
    session_id: UUID,
    question_id: UUID,
    payload: InterviewAnswerSaveRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InterviewSessionDetailResponse:
    return answer_service.save_answer_draft(
        session,
        user_id=current_user.id,
        session_id=session_id,
        question_id=question_id,
        payload=payload,
    )


@router.post(
    "/interview-sessions/{session_id}/questions/{question_id}/submit",
    response_model=InterviewSessionDetailResponse,
)
def submit_answer_endpoint(
    session_id: UUID,
    question_id: UUID,
    payload: InterviewAnswerSubmitRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> InterviewSessionDetailResponse:
    return answer_service.submit_answer(
        session,
        user_id=current_user.id,
        session_id=session_id,
        question_id=question_id,
        payload=payload,
        settings=settings,
    )


@router.post(
    "/interview-sessions/{session_id}/questions/{question_id}/skip",
    response_model=InterviewSessionDetailResponse,
)
def skip_question_endpoint(
    session_id: UUID,
    question_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InterviewSessionDetailResponse:
    return answer_service.skip_question(
        session,
        user_id=current_user.id,
        session_id=session_id,
        question_id=question_id,
    )


@router.post(
    "/interview-sessions/{session_id}/questions/{question_id}/followup",
    response_model=InterviewSessionDetailResponse,
)
def request_followup_endpoint(
    session_id: UUID,
    question_id: UUID,
    payload: InterviewFollowupRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> InterviewSessionDetailResponse:
    return answer_service.request_followup_for_question(
        session,
        user_id=current_user.id,
        session_id=session_id,
        question_id=question_id,
        payload=payload,
        settings=settings,
    )


@router.post(
    "/interview-sessions/{session_id}/complete",
    response_model=InterviewCompletionSummaryResponse,
)
def complete_interview_session_endpoint(
    session_id: UUID,
    payload: InterviewCompleteRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> InterviewCompletionSummaryResponse:
    return session_service.complete_session(
        session,
        user_id=current_user.id,
        session_id=session_id,
        payload=payload,
    )


@router.get(
    "/interview-sessions/{session_id}/summary",
    response_model=InterviewCompletionSummaryResponse,
)
def get_interview_summary_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> InterviewCompletionSummaryResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return session_service.get_session_summary(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )


@router.delete(
    "/interview-sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_interview_session_endpoint(
    session_id: UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    session_service.delete_session(
        session,
        user_id=current_user.id,
        session_id=session_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
