from fastapi import APIRouter, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.auth import CurrentUser
from app.core.database import DatabaseSession, database_unavailable
from app.core.errors import ApiError
from app.core.logging import logger
from app.repositories.profiles import get_or_create_profile, update_profile
from app.schemas.profile import AccountResponse, ProfileResponse, ProfileUpdate
from app.schemas.system import HealthResponse

router = APIRouter(tags=["account"])


@router.get("/auth/me")
def me(user: CurrentUser, response: Response) -> AccountResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return AccountResponse(id=user.id, email=user.email)


@router.get("/profile")
def profile(user: CurrentUser, session: DatabaseSession, response: Response) -> ProfileResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return ProfileResponse.model_validate(get_or_create_profile(session, user))


@router.patch("/profile")
def save_profile(
    user: CurrentUser, session: DatabaseSession, patch: ProfileUpdate, response: Response
) -> ProfileResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return ProfileResponse.model_validate(update_profile(session, user, patch))


@router.get("/ready", tags=["system"])
def readiness(request: Request) -> HealthResponse:
    factory = request.app.state.database_sessions
    if factory is None:
        raise ApiError(503, "database_unconfigured", "Profile storage is not configured.")
    try:
        with factory() as session:
            session.execute(text("SELECT 1 FROM public.profiles LIMIT 0"))
    except SQLAlchemyError as exc:
        logger.warning("Database readiness check failed (%s)", type(exc).__name__)
        raise database_unavailable() from None
    return HealthResponse()
