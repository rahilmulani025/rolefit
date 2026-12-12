from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx2
import jwt
import pytest

from app.core.auth import verify_user
from app.core.errors import ApiError
from app.core.settings import Settings

USER_ID = UUID("d9b60b49-91da-46c0-b323-7c765c8d342a")
ISSUER = "https://rolefit.example/auth/v1"
SIGNING_KEY = "synthetic-test-key-never-used-outside-these-tests"


@pytest.fixture
def auth_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        supabase_url="https://rolefit.example/",
        supabase_publishable_key="sb_publishable_test",
    )


def token(**overrides) -> str:
    claims = {
        "sub": str(USER_ID),
        "iss": ISSUER,
        "aud": "authenticated",
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        "role": "authenticated",
    }
    return jwt.encode(claims | overrides, SIGNING_KEY, algorithm="HS256")


def auth_stub(request: httpx2.Request) -> httpx2.Response:
    assert str(request.url) == f"{ISSUER}/user"
    assert request.headers["apikey"] == "sb_publishable_test"
    supplied = request.headers["Authorization"].removeprefix("Bearer ")
    try:
        jwt.decode(supplied, SIGNING_KEY, algorithms=["HS256"], options={"verify_aud": False})
    except jwt.InvalidTokenError:
        return httpx2.Response(401)
    return httpx2.Response(
        200,
        json={
            "id": str(USER_ID),
            "email": "candidate@example.test",
            "email_confirmed_at": "2026-12-12T08:00:00Z",
            "user_metadata": {"full_name": "  Synthetic Candidate  "},
        },
    )


def test_provider_verified_bearer(auth_settings: Settings) -> None:
    with httpx2.Client(transport=httpx2.MockTransport(auth_stub)) as client:
        user = verify_user(auth_settings, token(), client)
    assert (user.id, user.email, user.initial_name) == (
        USER_ID,
        "candidate@example.test",
        "Synthetic Candidate",
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "https://other.example/auth/v1"},
        {"aud": "anon"},
        {"sub": "bad-subject"},
        {"sub": "66f9e860-1074-4982-aa73-d891fdb98136"},
        {"role": "service_role"},
        {"exp": 1},
    ],
)
def test_rejects_invalid_claims(auth_settings: Settings, overrides: dict) -> None:
    with (
        httpx2.Client(transport=httpx2.MockTransport(auth_stub)) as client,
        pytest.raises(ApiError) as error,
    ):
        verify_user(auth_settings, token(**overrides), client)
    assert error.value.status == 401


def test_rejects_invalid_signature(auth_settings: Settings) -> None:
    header, payload, _signature = token().split(".")
    with (
        httpx2.Client(transport=httpx2.MockTransport(auth_stub)) as client,
        pytest.raises(ApiError) as error,
    ):
        verify_user(auth_settings, f"{header}.{payload}.bogus", client)
    assert error.value.status == 401


def test_requires_verified_email(auth_settings: Settings) -> None:
    def unverified(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"id": str(USER_ID), "email": "candidate@example.test"})

    with (
        httpx2.Client(transport=httpx2.MockTransport(unverified)) as client,
        pytest.raises(ApiError) as error,
    ):
        verify_user(auth_settings, token(), client)
    assert error.value.status == 403
    assert error.value.code == "email_unverified"


def test_provider_network_failure(auth_settings: Settings) -> None:
    def unavailable(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("test transport detail", request=request)

    with (
        httpx2.Client(transport=httpx2.MockTransport(unavailable)) as client,
        pytest.raises(ApiError) as error,
    ):
        verify_user(auth_settings, token(), client)
    assert error.value.status == 503
    assert "test transport detail" not in str(error.value)
