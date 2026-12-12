from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import ApiError
from app.core.logging import logger


def make_engine(url: str) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=2,
        pool_timeout=5,
        hide_parameters=True,
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
    )


def database_unavailable() -> ApiError:
    return ApiError(503, "database_unavailable", "Profile storage is temporarily unavailable.")


def get_db(request: Request, user: CurrentUser) -> Iterator[Session]:
    factory = request.app.state.database_sessions
    if factory is None:
        raise ApiError(503, "database_unconfigured", "Profile storage is not configured.")

    try:
        with factory.begin() as session:
            session.execute(
                text("SELECT set_config('request.jwt.claim.sub', :subject, true)"),
                {"subject": str(user.id)},
            )
            yield session
    except SQLAlchemyError as exc:
        logger.warning("Profile database operation failed (%s)", type(exc).__name__)
        raise database_unavailable() from None


DatabaseSession = Annotated[Session, Depends(get_db, scope="function")]
