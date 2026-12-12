import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, app_env="test")))


@pytest.mark.parametrize("path", ["/health", "/api/v1/health"])
def test_health(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_info(client: TestClient) -> None:
    response = client.get("/api/v1/info")
    assert response.status_code == 200
    assert response.json() == {"name": "RoleFit", "api_version": "v1", "environment": "test"}


def test_unknown_path_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


def test_development_docs() -> None:
    with TestClient(create_app(Settings(_env_file=None, app_env="development"))) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_docs_disabled_outside_development(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_cors_only_allows_configured_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["https://rolefit.example"]')
    with TestClient(create_app(Settings(_env_file=None, app_env="production"))) as client:
        allowed = client.get("/health", headers={"Origin": "https://rolefit.example"})
        denied = client.get("/health", headers={"Origin": "https://other.example"})
        assert allowed.headers["access-control-allow-origin"] == "https://rolefit.example"
        assert "access-control-allow-credentials" not in allowed.headers
        assert "access-control-allow-origin" not in denied.headers
