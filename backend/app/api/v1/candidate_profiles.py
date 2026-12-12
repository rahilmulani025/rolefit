from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession
from app.core.errors import ApiError
from app.repositories import candidate_profiles as cp_repo
from app.schemas.candidate_profile import (
    AICapabilityStatusResponse,
    CandidateProfileGenerateRequest,
    CandidateProfileResponse,
    CandidateProfileUpdateRequest,
)
from app.services.candidate_profile_service import (
    generate_candidate_profile_for_resume,
    get_ai_capabilities,
    regenerate_candidate_profile_by_id,
)

router = APIRouter(tags=["candidate-profiles"])


def _set_private_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


def _require_session_factory(request: Request):
    factory = request.app.state.database_sessions
    if factory is None:
        raise ApiError(503, "database_unconfigured", "Database storage is not configured.")
    return factory


@router.get("/ai/capabilities")
def ai_capabilities(
    request: Request, response: Response, user: CurrentUser
) -> AICapabilityStatusResponse:
    _ = user
    _set_private_headers(response)
    return AICapabilityStatusResponse(**get_ai_capabilities(request.app.state.settings))


@router.post("/resumes/{resume_id}/candidate-profile/generate", status_code=200)
def generate_candidate_profile(
    resume_id: UUID,
    body: CandidateProfileGenerateRequest,
    request: Request,
    response: Response,
    user: CurrentUser,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    factory = _require_session_factory(request)
    profile = generate_candidate_profile_for_resume(
        settings=request.app.state.settings,
        session_factory=factory,
        user=user,
        resume_id=resume_id,
        consent_external_ai=body.consent_external_ai,
        allow_fallback=body.allow_fallback,
        force_regenerate=False,
    )
    return CandidateProfileResponse.model_validate(profile)


@router.get("/resumes/{resume_id}/candidate-profile")
def get_candidate_profile_for_resume(
    resume_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    profile = cp_repo.get_candidate_profile_by_resume(session, user.id, resume_id)
    if profile is None:
        raise ApiError(404, "candidate_profile_not_found", "Candidate profile not found.")
    return CandidateProfileResponse.model_validate(profile)


@router.get("/candidate-profiles/{profile_id}")
def get_candidate_profile(
    profile_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    profile = cp_repo.get_candidate_profile_by_id(session, user.id, profile_id)
    if profile is None:
        raise ApiError(404, "candidate_profile_not_found", "Candidate profile not found.")
    return CandidateProfileResponse.model_validate(profile)


@router.patch("/candidate-profiles/{profile_id}")
def update_candidate_profile(
    profile_id: UUID,
    body: CandidateProfileUpdateRequest,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    profile = cp_repo.update_candidate_profile_data(session, user.id, profile_id, body.profile_data)
    if profile is None:
        raise ApiError(404, "candidate_profile_not_found", "Candidate profile not found.")
    return CandidateProfileResponse.model_validate(profile)


@router.post("/candidate-profiles/{profile_id}/confirm")
def confirm_candidate_profile(
    profile_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    profile = cp_repo.confirm_candidate_profile(session, user.id, profile_id)
    if profile is None:
        raise ApiError(404, "candidate_profile_not_found", "Candidate profile not found.")
    return CandidateProfileResponse.model_validate(profile)


@router.post("/candidate-profiles/{profile_id}/regenerate")
def regenerate_candidate_profile(
    profile_id: UUID,
    body: CandidateProfileGenerateRequest,
    request: Request,
    response: Response,
    user: CurrentUser,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    factory = _require_session_factory(request)
    profile = regenerate_candidate_profile_by_id(
        settings=request.app.state.settings,
        session_factory=factory,
        user=user,
        profile_id=profile_id,
        consent_external_ai=body.consent_external_ai,
        allow_fallback=body.allow_fallback,
    )
    return CandidateProfileResponse.model_validate(profile)


@router.post("/candidate-profiles/{profile_id}/accept-regeneration")
def accept_regeneration(
    profile_id: UUID,
    response: Response,
    user: CurrentUser,
    session: DatabaseSession,
) -> CandidateProfileResponse:
    _set_private_headers(response)
    profile = cp_repo.accept_pending_regeneration(session, user.id, profile_id)
    if profile is None:
        raise ApiError(
            404,
            "pending_regeneration_not_found",
            "No pending regenerated profile was found.",
        )
    return CandidateProfileResponse.model_validate(profile)
