import pytest
from pydantic import ValidationError

from app.core.settings import Settings


def test_environment_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.allowed_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]
    assert Settings(_env_file=None, app_env="production").allowed_origins == []
    assert Settings(_env_file=None, cors_allowed_origins=[]).allowed_origins == []


@pytest.mark.parametrize("origin", ["*", "https://*.example.com", "https://example.com/path"])
def test_rejects_invalid_origins(origin: str) -> None:
    with pytest.raises(ValidationError, match="explicit HTTP"):
        Settings(_env_file=None, cors_allowed_origins=[origin])


def test_accepts_supabase_origin_and_never_formats_credentials() -> None:
    settings = Settings(
        _env_file=None,
        supabase_url="https://rolefit.example/",
        supabase_publishable_key="sb_publishable_synthetic_value",
        database_url="postgresql+psycopg://runtime:synthetic-pass@db.example/rolefit?sslmode=require",
    )
    assert settings.supabase_url == "https://rolefit.example"
    assert "synthetic" not in repr(settings)


@pytest.mark.parametrize(
    "fields",
    [
        {"supabase_url": "https://rolefit.example/auth/v1"},
        {"supabase_url": "http://rolefit.example"},
        {"supabase_publishable_key": "sb_secret_legacy_synthetic"},
        {"database_url": "sqlite:///local.db"},
        {"database_url": "postgresql+psycopg://user:private@remote.example/db"},
    ],
)
def test_rejects_unsafe_configuration(fields: dict) -> None:
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, app_env="test", **fields)
    assert "private@" not in str(exc.value)
