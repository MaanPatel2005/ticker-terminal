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
