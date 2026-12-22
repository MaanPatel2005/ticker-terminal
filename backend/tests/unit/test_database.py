from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, inspect, select

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from app.db.models import Account, Base, Watchlist
from app.db.session import make_engine, run_migrations, seed
from app.db.types import Money


def test_migrations_create_exactly_the_model_schema(tmp_path: Path) -> None:
    # Fails when a model changes without a matching Alembic migration.
    url = f"sqlite:///{tmp_path / 'm.db'}"
    run_migrations(url)
    engine = create_engine(url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []
    assert {"account", "position", "orders", "transaction", "watchlist", "watchlist_item"} <= set(
        inspect(engine).get_table_names()
    )


def test_seed_is_idempotent(tmp_path: Path) -> None:
    from sqlalchemy.orm import Session

    url = f"sqlite:///{tmp_path / 's.db'}"
    run_migrations(url)
    engine = make_engine(url)
    with Session(engine) as db:
        seed(db)
        seed(db)
        assert db.get(Account, 1) is not None
        assert len(db.scalars(select(Watchlist)).all()) == 1


def test_money_type_round_trips_exactly() -> None:
    money = Money()
    dialect = create_engine("sqlite://").dialect
    stored = money.process_bind_param(Decimal("0.1") + Decimal("0.2"), dialect)
    assert stored == "0.3"
    assert money.process_result_value(stored, dialect) == Decimal("0.3")
    assert money.process_bind_param(None, dialect) is None
    assert money.process_result_value(None, dialect) is None


def test_money_type_uses_numeric_on_postgres() -> None:
    from sqlalchemy.dialects import postgresql

    dialect = postgresql.dialect()  # type: ignore[no-untyped-call]
    assert "NUMERIC" in str(Money().load_dialect_impl(dialect).compile(dialect=dialect))
    assert Money().process_bind_param(Decimal("1.5"), dialect) == Decimal("1.5")


def test_migration_moves_average_cost_into_cost_basis(tmp_path: Path) -> None:
    """Upgrading a 4a database keeps each position's cost: avg_cost x quantity."""
    from sqlalchemy import text

    from alembic import command
    from alembic.config import Config
    from app.db.session import BACKEND_DIR

    url = f"sqlite:///{tmp_path / 'upgrade.db'}"
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "488bd1745dc1")  # the Phase 4a schema
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO position (symbol, quantity, avg_cost, opened_at) "
                "VALUES ('AAPL', 3, '100.3333', '2026-06-15 16:00:00')"
            )
        )
    command.upgrade(config, "head")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT cost_basis FROM position")).scalar() == "300.9999"
    command.downgrade(config, "488bd1745dc1")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT avg_cost FROM position")).scalar() == "100.3333"


def _alembic_config(url: str):  # type: ignore[no-untyped-def]
    from alembic.config import Config
    from app.db.session import BACKEND_DIR

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    return config


def test_upgrade_gives_old_day_orders_a_deadline(tmp_path: Path) -> None:
    """Regression: Phase 4a orders became day orders that never expired."""
    from sqlalchemy import text

    from alembic import command

    url = f"sqlite:///{tmp_path / 'deadline.db'}"
    config = _alembic_config(url)
    command.upgrade(config, "488bd1745dc1")
    engine = create_engine(url)
    with engine.begin() as conn:
        # Queued Friday Jun 12 at 6 PM ET (22:00 UTC): meant for Monday's session.
        conn.execute(
            text(
                "INSERT INTO orders (symbol, side, type, quantity, status, created_at) VALUES "
                "('AAPL', 'buy', 'market', 1, 'pending', '2026-06-12 22:00:00'), "
                "('MSFT', 'buy', 'market', 1, 'filled', '2026-06-12 22:00:00')"
            )
        )
    command.upgrade(config, "head")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT symbol, expires_at FROM orders ORDER BY symbol")).all()
    assert str(rows[0][1]).startswith("2026-06-15 20:00:00")  # Monday 4 PM ET
    assert rows[1][1] is None  # filled orders are left alone


def test_downgrade_refuses_to_drop_limit_orders(tmp_path: Path) -> None:
    """Regression: rolling back turned a waiting limit order into a market order."""
    import pytest
    from sqlalchemy import text

    from alembic import command

    url = f"sqlite:///{tmp_path / 'rollback.db'}"
    config = _alembic_config(url)
    command.upgrade(config, "head")
    with create_engine(url).begin() as conn:
        conn.execute(
            text(
                "INSERT INTO orders (symbol, side, type, quantity, limit_price, time_in_force, "
                "status, created_at) VALUES "
                "('AAPL', 'buy', 'limit', 1, '90', 'gtc', 'pending', '2026-06-12 22:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO equity_snapshot (date, equity, cash, positions_value, recorded_at) "
                "VALUES ('2026-06-12', '101000', '101000', '0', '2026-06-12 20:30:00')"
            )
        )
    with create_engine(url).connect() as conn:
        version_before = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    with pytest.raises(RuntimeError, match="Cannot downgrade below Phase 4b"):
        command.downgrade(config, "488bd1745dc1")
    # Regression: the refusal used to leave later revisions (and their tables) already dropped.
    with create_engine(url).connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM equity_snapshot")).scalar() == 1
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == (
            version_before
        )


def test_downgrade_refuses_to_delete_saved_screens(tmp_path: Path) -> None:
    """Regression: rolling back the screener deleted saved screens for good."""
    import pytest
    from sqlalchemy import text

    from alembic import command

    url = f"sqlite:///{tmp_path / 'screens.db'}"
    config = _alembic_config(url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO saved_screen (name, filters, created_at) "
                "VALUES ('Cheap tech', '{}', '2026-06-12 22:00:00')"
            )
        )
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    with pytest.raises(RuntimeError, match="saved screen"):
        command.downgrade(config, "93a5f0eb6b15")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM saved_screen")).scalar() == "Cheap tech"
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == version


def test_downgrade_refuses_to_delete_alerts(tmp_path: Path) -> None:
    import pytest
    from sqlalchemy import text

    from alembic import command

    url = f"sqlite:///{tmp_path / 'alerts.db'}"
    config = _alembic_config(url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO alert (symbol, condition, threshold, active, created_at) "
                "VALUES ('AAPL', 'price_above', '350', 1, '2026-06-12 22:00:00')"
            )
        )
    with pytest.raises(RuntimeError, match="alert"):
        command.downgrade(config, "e67be775c320")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM alert")).scalar() == 1
