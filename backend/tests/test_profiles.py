from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.v1 import account
from app.core.auth import AuthenticatedUser, require_user
from app.core.database import get_db
from app.core.settings import Settings
from app.main import create_app
from app.schemas.profile import ProfileResponse

FIRST = UUID("d9b60b49-91da-46c0-b323-7c765c8d342a")
SECOND = UUID("66f9e860-1074-4982-aa73-d891fdb98136")


@pytest.fixture
def app():
    return create_app(
        Settings(
            _env_file=None,
            app_env="test",
            database_url=None,
            supabase_url=None,
            supabase_publishable_key=None,
            cors_allowed_origins=["http://localhost:3000"],
        )
    )


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/profile"),
        ("PATCH", "/api/v1/profile"),
    ],
)
def test_missing_authentication(app, method, path) -> None:
    response = TestClient(app).request(method, path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "unauthorized"


def test_missing_auth_configuration(app) -> None:
    response = TestClient(app).get("/api/v1/auth/me", headers={"Authorization": "Bearer test"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "auth_unconfigured"


@pytest.fixture
def signed_in(app):
    identity = AuthenticatedUser(FIRST, "candidate@example.test", "Original Name")
    app.app.dependency_overrides[require_user] = lambda: identity
    return identity


def test_identity_uses_verified_subject(app, signed_in) -> None:
    response = TestClient(app).get("/api/v1/auth/me", params={"id": str(SECOND)})
    assert response.json() == {"id": str(signed_in.id), "email": signed_in.email}
    assert response.headers["cache-control"] == "private, no-store"


def test_database_configuration(app, signed_in) -> None:
    client = TestClient(app)
    for path in ("/api/v1/profile", "/api/v1/ready"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "database_unconfigured"
    assert client.get("/health").status_code == 200


def test_database_errors_are_redacted(app, signed_in) -> None:
    class UnavailableFactory:
        def begin(self):
            raise OperationalError("SELECT secret input", {}, RuntimeError("private hostname"))

    app.app.state.database_sessions = UnavailableFactory()
    response = TestClient(app).get("/api/v1/profile")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "private hostname" not in response.text


def test_cors_allows_protected_api_headers(app) -> None:
    response = TestClient(app).options(
        "/api/v1/profile",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


@pytest.fixture
def profile_client(app, signed_in, monkeypatch):
    now = datetime.now(UTC)
    sessions = {}
    app.app.dependency_overrides[get_db] = lambda: sessions

    def get_profile(session, user):
        return session.setdefault(
            user.id,
            ProfileResponse(
                id=user.id,
                full_name=user.initial_name,
                career_stage=None,
                created_at=now,
                updated_at=now,
            ),
        )

    def persist(session, user, update):
        record = get_profile(session, user).model_copy(update=update.model_dump(exclude_unset=True))
        session[user.id] = record
        return record

    monkeypatch.setattr(account, "get_or_create_profile", get_profile)
    monkeypatch.setattr(account, "update_profile", persist)
    return TestClient(app)


@pytest.mark.parametrize(
    "patch",
    [
        {"id": str(SECOND)},
        {"email": "other@example.test"},
        {"career_stage": "unknown"},
        {"full_name": "  "},
        {"full_name": None},
        {},
    ],
)
def test_rejects_unauthorized_or_invalid_profile_fields(profile_client, patch) -> None:
    response = profile_client.patch("/api/v1/profile", json=patch)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_profile_paths_use_verified_subject_and_isolate_accounts(app, profile_client) -> None:
    client = profile_client
    assert client.get("/api/v1/profile").json()["id"] == str(FIRST)
    response = client.patch(
        "/api/v1/profile",
        params={"id": str(SECOND)},
        json={"full_name": "  New Name  ", "career_stage": "student"},
    )
    assert response.status_code == 200
    assert response.json()["id"] == str(FIRST)
    assert response.json()["full_name"] == "New Name"
    assert response.json()["career_stage"] == "student"
    assert (
        client.patch("/api/v1/profile", json={"career_stage": None}).json()["career_stage"] is None
    )

    app.app.dependency_overrides[require_user] = lambda: AuthenticatedUser(
        SECOND, "other@example.test", "Other Candidate"
    )
    profile = client.get("/api/v1/profile").json()
    assert (profile["id"], profile["full_name"]) == (str(SECOND), "Other Candidate")
