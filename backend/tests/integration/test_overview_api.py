from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.core.cache import TTLCache
from app.main import create_app
from app.services.econ import EconService
from app.services.market_overview import MarketOverviewService
from app.services.symbols import SymbolDirectory
from tests.fakes import FIXED_NOW, SYMBOLS
from tests.unit.test_econ import FakeFred
from tests.unit.test_market_overview import FakeBatchProvider


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[deps.get_market_overview_service] = lambda: MarketOverviewService(
        [FakeBatchProvider()],
        SymbolDirectory(SYMBOLS),
        TTLCache(),
        clock=lambda: FIXED_NOW,
        run_in_background=lambda task: task(),
    )
    app.dependency_overrides[deps.get_econ_service] = lambda: EconService(
        [FakeFred()], TTLCache(), clock=lambda: FIXED_NOW
    )
    with TestClient(app) as c:
        yield c


def test_market_endpoints(client: TestClient) -> None:
    assert client.get("/api/market/status").json()["state"] in {"pre", "open", "post", "closed"}
    assert len(client.get("/api/market/indices").json()) == 5
    assert len(client.get("/api/market/sectors").json()) == 11
    snapshot = client.get("/api/market/snapshot").json()
    assert set(snapshot) >= {"breadth", "gainers", "losers", "most_active", "stocks"}


def test_econ_endpoints(client: TestClient) -> None:
    assert len(client.get("/api/econ/overview").json()) == 6
    series = client.get("/api/econ/series/gdp", params={"years": 5}).json()
    assert series["title"].startswith("Real GDP")
    assert client.get("/api/econ/series/nope").status_code == 404
    assert client.get("/api/econ/series/gdp", params={"years": 0}).status_code == 422
    curves = client.get("/api/econ/yield-curve").json()["curves"]
    assert [c["label"] for c in curves] == ["Latest", "1 month ago", "1 year ago"]


def test_real_wiring(monkeypatch: pytest.MonkeyPatch) -> None:
    deps.get_econ_service.cache_clear()
    monkeypatch.setattr(deps.get_settings(), "fred_api_key", "")
    assert [p.name for p in deps.get_econ_service()._providers] == ["fred-csv"]
    deps.get_econ_service.cache_clear()
    monkeypatch.setattr(deps.get_settings(), "fred_api_key", "k")
    assert [p.name for p in deps.get_econ_service()._providers] == ["fred-api", "fred-csv"]
    deps.get_econ_service.cache_clear()
    deps.get_market_overview_service.cache_clear()
    assert deps.get_market_overview_service() is deps.get_market_overview_service()
    deps.get_market_overview_service.cache_clear()
