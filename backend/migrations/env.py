from alembic import context
from sqlalchemy import MetaData
from sqlalchemy.sql.schema import BLANK_SCHEMA

import app.models.candidate_profile  # noqa: F401
import app.models.evaluation  # noqa: F401
import app.models.interview  # noqa: F401
import app.models.job_analysis  # noqa: F401
import app.models.optimization  # noqa: F401
import app.models.resume  # noqa: F401
import app.models.resume_export  # noqa: F401
from app.core.database import make_engine
from app.core.settings import get_settings
from app.models.profile import Base


# PostgreSQL reflection omits the default schema from foreign-key definitions.
def _strip_public_fk_schema(_table, _to_schema, _constraint, referred_schema):
    return BLANK_SCHEMA if referred_schema == "public" else referred_schema


migration_metadata = MetaData()
for table in Base.metadata.tables.values():
    table.to_metadata(
        migration_metadata,
        schema=None if table.schema == "public" else table.schema,
        referred_schema_fn=_strip_public_fk_schema,
    )


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name in (None, "public")
    if type_ == "table":
        return name in migration_metadata.tables
    return True


def include_object(object_, name, type_, reflected, compare_to):
    return not getattr(object_, "info", {}).get("managed_externally", False)


def run_migrations() -> None:
    if context.is_offline_mode():
        context.configure(
            dialect_name="postgresql", literal_binds=True, version_table_schema="public"
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    admin_url = get_settings().migration_database_url
    if admin_url is None:
        raise SystemExit("Set MIGRATION_DATABASE_URL in backend/.env before running Alembic.")
    engine = make_engine(admin_url.get_secret_value())
    try:
        with engine.connect() as connection:
            if connection.dialect.default_schema_name != "public":
                raise SystemExit("The Alembic connection must have public as its default schema.")
            context.configure(
                connection=connection,
                target_metadata=migration_metadata,
                include_name=include_name,
                include_object=include_object,
                version_table_schema="public",
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
