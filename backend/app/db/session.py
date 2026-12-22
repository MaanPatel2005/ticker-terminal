"""Database engine, sessions, migrations, and first-run seed data."""

from collections.abc import Iterator
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.models import Account, AppMeta, Watchlist, WatchlistItem

BACKEND_DIR = Path(__file__).resolve().parents[2]

DEFAULT_STARTING_CASH = Decimal("100000")
DEFAULT_COMMISSION = Decimal("1.00")
DEFAULT_WATCHLIST = ["SPY", "AAPL", "MSFT"]


def make_engine(url: str) -> Engine:
    engine = create_engine(
        url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {}
    )
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(conn, _record):  # type: ignore[no-untyped-def]
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")  # SQLite ignores foreign keys by default
            cursor.close()

    return engine


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    with get_session_factory()() as session:
        yield session


def run_migrations(url: str) -> None:
    """Bring the database schema up to date (same as `alembic upgrade head`)."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    # The app has already set up logging (text or JSON). Without this, alembic.ini's
    # logging section would replace those handlers for the rest of the process.
    config.attributes["skip_logging"] = True
    command.upgrade(config, "head")


def seed(session: Session) -> None:
    """On first run, create the single paper account and a starter watchlist.

    The account marks the first run: if it exists, nothing is added, so a
    watchlist the user deleted does not come back after a restart.
    """
    if session.get(Account, 1) is not None:
        return
    session.add(
        Account(
            id=1,
            cash=DEFAULT_STARTING_CASH,
            starting_cash=DEFAULT_STARTING_CASH,
            commission=DEFAULT_COMMISSION,
        )
    )
    session.add(
        Watchlist(name="Watchlist", items=[WatchlistItem(symbol=s) for s in DEFAULT_WATCHLIST])
    )
    session.commit()


class DataSourceMismatch(RuntimeError):
    """The database belongs to the other data source (live vs demo)."""


def check_data_source(session: Session, data_provider: str) -> None:
    """Tag a new database with its data source, and refuse one tagged otherwise.

    A demo (DATA_PROVIDER=fake) pointed at the live database would let the order
    and alert jobs fill real pending orders and fire real alerts at made-up
    prices, so the app stops at startup instead.
    """
    tag = session.get(AppMeta, "data_provider")
    if tag is None:
        session.add(AppMeta(key="data_provider", value=data_provider))
        session.commit()
        return
    if tag.value != data_provider:
        raise DataSourceMismatch(
            f"This database holds a {tag.value!r} data account, but DATA_PROVIDER is "
            f"{data_provider!r}. Use a separate DATABASE_URL for the demo."
        )
