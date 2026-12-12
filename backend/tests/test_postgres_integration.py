"""Opt-in PostgreSQL check. Supply a fresh, disposable loopback database."""

import os
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url

from app.core.auth import AuthenticatedUser, require_user
from app.core.database import make_engine
from app.core.settings import Settings, get_settings
from app.main import create_app

FIRST = UUID("d9b60b49-91da-46c0-b323-7c765c8d342a")
SECOND = UUID("66f9e860-1074-4982-aa73-d891fdb98136")

BOOTSTRAP = (
    "CREATE ROLE anon NOLOGIN",
    "CREATE ROLE authenticated NOLOGIN",
    "CREATE ROLE service_role NOLOGIN",
    "CREATE ROLE rolefit_runtime LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS",
    "CREATE SCHEMA auth",
    "CREATE TABLE auth.users (id uuid PRIMARY KEY)",
    """CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$
       SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid
       $$""",
    "CREATE SCHEMA storage",
    "CREATE TABLE storage.objects (bucket_id text, name text, owner_id text)",
    """CREATE FUNCTION storage.foldername(name text) RETURNS text[] LANGUAGE sql IMMUTABLE AS $$
       SELECT string_to_array(name, '/')
       $$""",
    "ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY",
    "GRANT USAGE ON SCHEMA storage TO authenticated",
    "GRANT SELECT ON storage.objects TO authenticated",
)


def set_subject(connection, subject) -> None:
    connection.execute(
        text("SELECT set_config('request.jwt.claim.sub', :subject, true)"),
        {"subject": str(subject)},
    )


def test_profile_migration_runtime_and_rls(monkeypatch: pytest.MonkeyPatch) -> None:
    value = os.getenv("ROLEFIT_TEST_POSTGRES_URL")
    if not value:
        pytest.skip("Set ROLEFIT_TEST_POSTGRES_URL to run against disposable local PostgreSQL.")
    url = make_url(value)
    assert url.drivername == "postgresql+psycopg" and not url.query
    assert url.host in {"localhost", "127.0.0.1", "::1"}
    assert url.database == "rolefit_m2_test"
    admin = make_engine(value)
    runtime_url = URL.create(
        drivername=url.drivername,
        username="rolefit_runtime",
        host=url.host,
        port=url.port,
        database=url.database,
        query=url.query,
    )
    runtime = make_engine(runtime_url.render_as_string(hide_password=False))
    try:
        with admin.begin() as connection:
            for statement in BOOTSTRAP:
                connection.exec_driver_sql(statement)
            for subject in (FIRST, SECOND):
                connection.execute(text("INSERT INTO auth.users VALUES (:id)"), {"id": subject})
                connection.execute(
                    text("INSERT INTO storage.objects VALUES ('resumes', :path, :owner)"),
                    {"path": f"{subject}/resume/original.pdf", "owner": str(subject)},
                )

        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        monkeypatch.setenv("MIGRATION_DATABASE_URL", value)
        get_settings.cache_clear()
        try:
            command.upgrade(config, "head")
            command.check(config)
        finally:
            get_settings.cache_clear()

        with admin.begin() as connection:
            connection.exec_driver_sql("GRANT USAGE ON SCHEMA public TO rolefit_runtime")
            connection.exec_driver_sql("GRANT SELECT ON public.profiles TO rolefit_runtime")
            connection.exec_driver_sql(
                "GRANT INSERT (id, full_name) ON public.profiles TO rolefit_runtime"
            )
            connection.exec_driver_sql(
                "GRANT UPDATE (full_name, career_stage) ON public.profiles TO rolefit_runtime"
            )

        app = create_app(
            Settings(
                _env_file=None,
                app_env="test",
                database_url=runtime_url.render_as_string(hide_password=False),
            )
        )
        user = AuthenticatedUser(FIRST, "first@example.test", "First Candidate")
        app.app.dependency_overrides[require_user] = lambda: user
        with TestClient(app) as client:
            assert client.get("/api/v1/ready").status_code == 200
            first = client.get("/api/v1/profile")
            assert first.status_code == 200, first.text
            assert first.json()["full_name"] == "First Candidate"
            changed = client.patch(
                "/api/v1/profile",
                json={"full_name": "Updated Candidate", "career_stage": "student"},
            )
            assert changed.status_code == 200, changed.text
            assert changed.json()["updated_at"] > first.json()["updated_at"]
            assert client.get("/api/v1/profile").json() == changed.json()
            user = AuthenticatedUser(SECOND, "second@example.test", "Second Candidate")
            other = client.get("/api/v1/profile").json()
            assert other["id"] == str(SECOND)
            assert other["full_name"] == "Second Candidate"

        with runtime.begin() as connection:
            set_subject(connection, SECOND)
            assert connection.execute(text("SELECT id FROM public.profiles")).scalars().all() == [
                SECOND
            ]
            assert (
                connection.execute(
                    text("UPDATE public.profiles SET full_name = 'Wrong owner' WHERE id = :id"),
                    {"id": FIRST},
                ).rowcount
                == 0
            )
        with runtime.begin() as connection:
            assert connection.execute(text("SELECT id FROM public.profiles")).scalars().all() == []

        with admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE authenticated")
            set_subject(connection, FIRST)
            paths = connection.execute(text("SELECT name FROM storage.objects")).scalars().all()
            assert paths == [f"{FIRST}/resume/original.pdf"]
    finally:
        runtime.dispose()
        admin.dispose()
