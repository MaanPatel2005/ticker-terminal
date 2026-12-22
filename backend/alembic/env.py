"""Alembic migration environment.

Run migrations with `alembic upgrade head` (the app also does this on startup).
Create a new migration after changing app/db/models.py with:
    alembic revision --autogenerate -m "describe the change"
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, event, pool

from alembic import context
from app.core.config import get_settings
from app.db.models import Base

config = context.config
if config.config_file_name is not None and not config.attributes.get("skip_logging"):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", get_settings().database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    is_sqlite = connectable.dialect.name == "sqlite"
    if is_sqlite:
        # Python's sqlite3 driver commits before DDL statements by default, so a
        # failing migration could leave earlier steps applied (for example a
        # refused downgrade after a table was already dropped). Take over
        # transaction control so the whole run commits or rolls back together.
        @event.listens_for(connectable, "connect")
        def _manual_transactions(dbapi_connection, _record):  # type: ignore[no-untyped-def]
            dbapi_connection.isolation_level = None

        @event.listens_for(connectable, "begin")
        def _begin(connection):  # type: ignore[no-untyped-def]
            connection.exec_driver_sql("BEGIN")

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # SQLite cannot ALTER most columns in place; batch mode rebuilds tables.
            render_as_batch=True,
            transactional_ddl=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
