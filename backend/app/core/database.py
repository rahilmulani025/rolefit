from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import ApiError
from app.core.logging import logger

_BUNDLED_SUPABASE_CA = Path(__file__).resolve().parents[1] / "certs" / "supabase-ca.crt"


def _normalize_db_url(raw_url: str) -> str:
    url = make_url(raw_url)
    sslrootcert = url.query.get("sslrootcert")
    if sslrootcert and not Path(str(sslrootcert)).is_file() and _BUNDLED_SUPABASE_CA.is_file():
        q = dict(url.query)
        q["sslrootcert"] = str(_BUNDLED_SUPABASE_CA)
        return url.set(query=q).render_as_string(hide_password=False)
    return raw_url


def make_engine(url: str) -> Engine:
    return create_engine(
        _normalize_db_url(url),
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
