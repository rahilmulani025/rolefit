from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import httpx2
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import ApiError
from app.core.settings import Settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    email: str
    initial_name: str | None


def unauthenticated() -> ApiError:
    return ApiError(
        401, "unauthorized", "Sign in again to continue.", {"WWW-Authenticate": "Bearer"}
    )


def verify_user(settings: Settings, token: str, client: httpx2.Client) -> AuthenticatedUser:
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise ApiError(503, "auth_unconfigured", "Authentication is not configured.")

    # Supabase validates the signature using the project's current signing configuration.
    issuer = f"{settings.supabase_url}/auth/v1"
    try:
        response = client.get(
            f"{issuer}/user",
            headers={
                "apikey": settings.supabase_publishable_key.get_secret_value(),
                "Authorization": f"Bearer {token}",
            },
        )
    except httpx2.RequestError:
        raise ApiError(
            503, "auth_unavailable", "Authentication is temporarily unavailable."
        ) from None
    if response.status_code in {400, 401, 403, 404, 422}:
        raise unauthenticated()
    if response.status_code != 200:
        raise ApiError(503, "auth_unavailable", "Authentication is temporarily unavailable.")

    # Inspect claims only after the configured Auth server accepted the same bearer token.
    try:
        claims = jwt.decode(
            token,
            options={
                "verify_signature": False,
                "verify_exp": True,
                "verify_iss": True,
                "verify_aud": True,
                "verify_nbf": True,
                "verify_iat": True,
                "require": ["sub", "iss", "aud", "exp"],
            },
            issuer=issuer,
            audience="authenticated",
        )
        subject = UUID(claims["sub"])
        user = response.json()
        if (
            claims.get("role") != "authenticated"
            or subject.int == 0
            or UUID(user["id"]) != subject
            or not isinstance(user.get("email"), str)
            or not user["email"]
        ):
            raise ValueError("Invalid user identity")
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError, AttributeError):
        raise unauthenticated() from None

    if not user.get("email_confirmed_at"):
        raise ApiError(403, "email_unverified", "Verify your email to continue.")
    metadata = user.get("user_metadata")
    name = metadata.get("full_name") if isinstance(metadata, dict) else None
    if isinstance(name, str):
        name = name.strip()
    initial_name = (
        name if isinstance(name, str) and 2 <= len(name) <= 100 and "\x00" not in name else None
    )
    return AuthenticatedUser(subject, user["email"], initial_name)


def require_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> AuthenticatedUser:
    if credentials is None or len(credentials.credentials) > 8192:
        raise unauthenticated()
    with httpx2.Client(timeout=5.0, follow_redirects=False) as client:
        return verify_user(request.app.state.settings, credentials.credentials, client)


CurrentUser = Annotated[AuthenticatedUser, Depends(require_user)]
