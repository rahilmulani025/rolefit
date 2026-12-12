from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker
from starlette.middleware.cors import CORSMiddleware

from app.api.v1.router import API_VERSION, APP_NAME, create_router, health
from app.core.database import make_engine
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, logger
from app.core.settings import Settings, get_settings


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
