"""Tests against a real Postgres, the database used in Docker.

Skipped unless TEST_POSTGRES_URL is set, for example (CI sets it):
    TEST_POSTGRES_URL=postgresql+psycopg://ticker:ticker@localhost:55432/ticker_test
"""

import os
import threading
import time
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from app.core.locks import ProcessLock
from app.db.models import Base
from app.db.session import seed
from tests.unit.test_database import _alembic_config

URL = os.environ.get("TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_POSTGRES_URL not set")


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(URL)
    with engine.begin() as conn:  # start from an empty database every time
        # A connection left idle inside a transaction would make DROP wait forever.
        conn.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = current_database() AND pid <> pg_backend_pid()"
            )
        )
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(_alembic_config(URL), "head")
    yield engine
    engine.dispose()


def test_migrations_match_the_models_on_postgres(engine: Engine) -> None:
    with engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []


def test_full_downgrade_and_upgrade_on_postgres(engine: Engine) -> None:
    config = _alembic_config(URL)
    command.downgrade(config, "base")
    command.upgrade(config, "head")


def test_money_is_exact_numeric_on_postgres(engine: Engine) -> None:
    from tests.unit.test_trading import Env

    env = Env()
    env.db = sessionmaker(bind=engine, expire_on_commit=False)()
    seed(env.db)
    env.provider.price = 0.1
    env.order("buy", 3)
    env.db.expire_all()
    assert env.cash == Decimal("99998.70")
    env.db.close()  # don't leave a transaction open for the next test
    with engine.connect() as conn:
        column_type = conn.execute(
            text(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_name = 'account' AND column_name = 'cash'"
            )
        ).scalar()
    assert column_type == "numeric"


def test_advisory_lock_is_shared_across_processes(engine: Engine) -> None:
    # Two ProcessLock objects stand in for the API and the worker: different
    # thread locks, so only the database can make the second one wait.
    api, worker = ProcessLock(engine), ProcessLock(engine)
    assert api.cross_process and worker.cross_process
    events: list[str] = []

    def worker_fill() -> None:
        with worker:
            events.append("worker in")

    with api:
        t = threading.Thread(target=worker_fill)
        t.start()
        time.sleep(0.3)
        events.append("api done")
    t.join(timeout=5)
    assert events == ["api done", "worker in"]


def test_seed_and_session_work_on_postgres(engine: Engine) -> None:
    with Session(engine) as db:
        seed(db)
        seed(db)
        count = db.execute(text("SELECT COUNT(*) FROM account")).scalar()
    assert count == 1
