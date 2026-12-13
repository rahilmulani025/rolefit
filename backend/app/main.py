import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from sqlalchemy.orm import sessionmaker
from starlette.middleware.cors import CORSMiddleware

from app.api.v1.router import API_VERSION, APP_NAME, create_router, health
from app.core.database import make_engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, logger
from app.core.settings import Settings, get_settings

_SAFE_REQ_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def create_app(settings: Settings | None = None) -> CORSMiddleware:
    settings = settings if settings is not None else get_settings()
    development = settings.app_env == "development"
    configure_logging(settings.log_level)
    engine = (
        make_engine(settings.database_url.get_secret_value()) if settings.database_url else None
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    api = FastAPI(
        title=APP_NAME,
        version=API_VERSION,
        docs_url="/docs" if development else None,
        redoc_url="/redoc" if development else None,
        openapi_url="/openapi.json" if development else None,
        lifespan=lifespan,
    )
    api.state.settings = settings
    api.state.database_sessions = sessionmaker(engine) if engine is not None else None
    api.add_api_route("/health", health, methods=["GET"], tags=["system"], summary="Service health")
    api.include_router(create_router(settings))
    register_error_handlers(api)

    @api.middleware("http")
    async def security_and_request_id_middleware(request: Request, call_next) -> Response:
        incoming_id = request.headers.get("X-Request-ID", "").strip()
        req_id = incoming_id if _SAFE_REQ_ID_RE.match(incoming_id) else uuid4().hex[:16]
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", req_id)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=()")
        return response

    logger.info("Configured %s API for %s", APP_NAME, settings.app_env)

    return CORSMiddleware(
        api,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Authorization", "Content-Type"],
        expose_headers=[
            "Content-Disposition",
            "X-RoleFit-Export-Filename",
            "X-RoleFit-Export-Id",
            "X-RoleFit-Readability-Score",
            "X-RoleFit-Validation-Status",
            "X-RoleFit-Page-Count",
            "X-RoleFit-Readability-Report",
        ],
    )


app = create_app()
