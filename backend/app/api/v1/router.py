from fastapi import APIRouter

from app.api.v1.account import router as account_router
from app.api.v1.analyses import router as analyses_router
from app.api.v1.candidate_profiles import router as candidate_profiles_router
from app.api.v1.evaluations import router as evaluations_router
from app.api.v1.interviews import router as interviews_router
from app.api.v1.optimizations import router as optimizations_router
from app.api.v1.resume_exports import router as resume_exports_router
from app.api.v1.resumes import router as resumes_router
from app.api.v1.speech import router as speech_router
from app.core.settings import Settings
from app.schemas.system import HealthResponse, InfoResponse

APP_NAME = "RoleFit"
API_VERSION = "v1"


def health() -> HealthResponse:
    return HealthResponse()


def create_router(settings: Settings) -> APIRouter:
    router = APIRouter(prefix=f"/api/{API_VERSION}", tags=["system"])
    router.include_router(account_router)
    router.include_router(resumes_router)
    router.include_router(candidate_profiles_router)
    router.include_router(analyses_router)
    router.include_router(optimizations_router)
    router.include_router(resume_exports_router)
    router.include_router(interviews_router)
    router.include_router(evaluations_router)
    router.include_router(speech_router)
    router.add_api_route("/health", health, methods=["GET"], summary="API health")

    @router.get("/info")
    def info() -> InfoResponse:
        return InfoResponse(name=APP_NAME, api_version=API_VERSION, environment=settings.app_env)

    return router
