"""Forecast endpoints and service, on deterministic made-up data."""

from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_forecast_service
from app.core.cache import TTLCache
from app.main import create_app
from app.providers.fake_provider import FakeDataProvider, FakeEconProvider
from app.schemas.forecast import ValuePoint
from app.services.econ import EconService
from app.services.forecast_service import BadHorizon, ForecastService, to_regular
from app.services.market_data import MarketDataService
from tests.fakes import FIXED_NOW, directory

# FIXED_NOW is Monday June 15, 2026 at noon ET: the market is open, so today's
# daily bar is still moving and must not be used.


class CountingEcon(EconService):
    calls = 0

    def series(self, key: str, years: int = 10):  # type: ignore[no-untyped-def]
        CountingEcon.calls += 1
        return super().series(key, years)


def make_service() -> ForecastService:
    clock = lambda: FIXED_NOW  # noqa: E731
    market = MarketDataService(
        [FakeDataProvider(clock=clock)], directory(), TTLCache(), clock=clock
    )
    econ = CountingEcon([FakeEconProvider()], TTLCache(), clock=clock)
    return ForecastService(market, econ, TTLCache(), clock=clock)


@pytest.fixture
def service() -> ForecastService:
    return make_service()


@pytest.fixture
def api(service: ForecastService) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_forecast_service] = lambda: service
    with TestClient(app) as client:
        yield client


def test_stock_forecast_uses_settled_sessions_and_future_trading_days(api: TestClient) -> None:
    body = api.get("/api/forecast/stock/aapl?horizon=5").json()
    assert body["kind"] == "stock" and body["id"] == "AAPL"
    assert body["frequency"] == "Daily (trading days)" and body["step_label"] == "trading day"
    assert body["history"][-1]["date"] == "2026-06-12"  # Friday; Monday's bar is unfinished
    models = {m["key"]: m for m in body["models"]}
    assert set(models) == {"naive", "drift", "ets", "arima"}
    dates = [p["date"] for p in models["naive"]["forecast"]]
    # June 19 (Juneteenth) is a market holiday.
    assert dates == ["2026-06-15", "2026-06-16", "2026-06-17", "2026-06-18", "2026-06-22"]
    for m in body["models"]:
        assert all(p["lower"] <= p["mean"] <= p["upper"] for p in m["forecast"])
        assert m["backtest"]["origins"] > 0 and m["backtest"]["mae"] is not None
    assert models["naive"]["backtest"]["skill"] == 0
    assert body["best"] in models
    assert body["decomposition"] is None  # no meaningful season in daily prices
    assert body["level"] == 0.8


def test_econ_forecast_has_month_dates_and_a_decomposition(api: TestClient) -> None:
    body = api.get("/api/forecast/econ/unemployment?horizon=3").json()
    assert body["frequency"] == "Monthly" and body["units"] == "%"
    last = date.fromisoformat(body["history"][-1]["date"])
    first_future = date.fromisoformat(body["models"][0]["forecast"][0]["date"])
    assert first_future.day == 1 and (first_future.month - last.month) % 12 == 1
    d = body["decomposition"]
    assert d["period"] == 12 and 0 <= d["seasonal_strength"] <= 1
    assert len(d["points"]) == len(body["history"])


def test_daily_econ_series_are_averaged_by_month(api: TestClient) -> None:
    body = api.get("/api/forecast/econ/treasury_10y?horizon=2").json()
    assert body["frequency"] == "Monthly"
    assert all(date.fromisoformat(p["date"]).day == 1 for p in body["history"])


def test_horizons_are_checked(api: TestClient) -> None:
    assert api.get("/api/forecast/stock/AAPL?horizon=64").status_code == 422
    assert api.get("/api/forecast/stock/AAPL?horizon=0").status_code == 422
    assert api.get("/api/forecast/econ/cpi?horizon=25").status_code == 422
    # GDP is quarterly: at most 8 quarters ahead.
    response = api.get("/api/forecast/econ/gdp?horizon=12")
    assert response.status_code == 422 and "8 quarters" in response.json()["detail"]


def test_unknown_symbols_and_series_are_404(api: TestClient) -> None:
    assert api.get("/api/forecast/stock/NOPE").status_code == 404
    assert api.get("/api/forecast/econ/nope").status_code == 404


def test_results_are_cached(service: ForecastService) -> None:
    CountingEcon.calls = 0
    first = service.econ("cpi", 6)
    second = service.econ("cpi", 6)
    assert first is second  # models ran once


def test_too_little_history_is_a_clear_error(service: ForecastService) -> None:
    service._market.history = lambda *a, **k: type(  # type: ignore[method-assign]
        "H", (), {"bars": [], "symbol": "AAPL", "source": "fake"}
    )()
    with pytest.raises(BadHorizon, match="Not enough price history"):
        service.stock("AAPL", 5)


def test_daily_points_become_monthly_averages() -> None:
    points = [
        ValuePoint(date=date(2026, 1, 5), value=1.0),
        ValuePoint(date=date(2026, 1, 20), value=3.0),
        ValuePoint(date=date(2026, 2, 2), value=5.0),
    ]
    monthly, freq = to_regular(points, "Daily")
    assert [(p.date, p.value) for p in monthly] == [
        (date(2026, 1, 1), 2.0),
        (date(2026, 2, 1), 5.0),
    ]
    assert freq.label == "Monthly"
