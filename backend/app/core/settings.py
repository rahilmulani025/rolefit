from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
AIProviderName = Literal["groq", "gemini"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_ignore_empty=True,
        hide_input_in_errors=True,
        extra="ignore",
    )

    app_env: Environment = "development"
    log_level: LogLevel = "INFO"
    cors_allowed_origins: list[str] | None = None
    supabase_url: str | None = None
    supabase_publishable_key: SecretStr | None = None
    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None

    # AI provider configuration (backend-only)
    ai_provider: AIProviderName | None = "groq"
    ai_fallback_provider: AIProviderName | None = "gemini"
    ai_fallback_enabled: bool = False
    groq_api_key: SecretStr | None = None
    groq_model: str | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None
    ai_timeout_seconds: int = Field(default=60, ge=5, le=180)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_max_input_chars: int = Field(default=32_000, ge=1000, le=120_000)
    ai_max_output_tokens: int = Field(default=4096, ge=256, le=16_384)

    # M10 Speech-to-Text configuration (backend-only)
    stt_provider: Literal["groq"] = "groq"
    stt_enabled: bool = True
    groq_stt_model: str = "whisper-large-v3-turbo"
    stt_timeout_seconds: int = Field(default=45, ge=5, le=120)
    stt_max_audio_mb: int = Field(default=10, ge=1, le=25)
    stt_max_duration_seconds: int = Field(default=180, ge=10, le=600)

    @field_validator("supabase_url")
    @classmethod
    def validate_supabase_url(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        value = value.rstrip("/")
        url = urlsplit(value)
        local = (
            info.data.get("app_env") in {"development", "test"}
            and url.scheme == "http"
            and url.hostname in {"localhost", "127.0.0.1", "::1"}
        )
        if (
            (url.scheme != "https" and not local)
            or not url.hostname
            or url.username is not None
            or f"{url.scheme}://{url.netloc}" != value
            or any(char.isspace() for char in value)
        ):
            raise ValueError("Use the Supabase project origin without a path")
        _ = url.port
        return value

    @field_validator("supabase_publishable_key")
    @classmethod
    def validate_publishable_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().startswith("sb_publishable_"):
            raise ValueError("Use a Supabase publishable key")
        return value

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            url = make_url(value.get_secret_value())
            if url.drivername != "postgresql+psycopg" or not (url.host and url.database):
                raise ValueError
        except (ArgumentError, ValueError):
            raise ValueError("Use a postgresql+psycopg:// connection URL") from None
        if url.host not in {"localhost", "127.0.0.1", "::1"} and url.query.get("sslmode") not in {
            "require",
            "verify-ca",
            "verify-full",
        }:
            raise ValueError("Remote PostgreSQL connections require TLS")
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_origins(cls, origins: list[str] | None) -> list[str] | None:
        for origin in origins or []:
            url = urlsplit(origin)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username is not None
                or "*" in origin
                or f"{url.scheme}://{url.netloc}" != origin
                or any(char.isspace() for char in origin)
            ):
                raise ValueError("CORS entries must be explicit HTTP(S) origins")
            _ = url.port  # Reject malformed ports.
        return origins

    @property
    def allowed_origins(self) -> list[str]:
        if self.cors_allowed_origins is not None:
            return self.cors_allowed_origins
        if self.app_env == "development":
            return ["http://localhost:3000", "http://127.0.0.1:3000"]
        return []


@lru_cache
def get_settings() -> Settings:
    return Settings()
