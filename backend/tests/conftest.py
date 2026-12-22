import os
import tempfile
from pathlib import Path

# Before anything imports the app: use a throwaway database and no background jobs,
# so tests never touch backend/ticker_terminal.db.
_TEST_DB = Path(tempfile.mkdtemp(prefix="ticker-tests-")) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["ENABLE_JOBS"] = "false"

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_market_data_service, get_symbol_directory
from app.core.cache import TTLCache
from app.main import create_app
from app.services.market_data import MarketDataService
from tests.fakes import FIXED_NOW, FakeProvider, directory


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def service(provider: FakeProvider) -> MarketDataService:
    return MarketDataService([provider], directory(), TTLCache(), clock=lambda: FIXED_NOW)


@pytest.fixture
def client(service: MarketDataService) -> Iterator[TestClient]:
    """API client wired to fake data. Never touches the network."""
    app = create_app()
    app.dependency_overrides[get_market_data_service] = lambda: service
    app.dependency_overrides[get_symbol_directory] = directory
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _no_real_pauses(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rate-limit pauses in the Yahoo provider must never slow the test suite down."""
    from app.providers import yfinance_provider

    monkeypatch.setattr(yfinance_provider, "_pause", lambda _seconds: None)
