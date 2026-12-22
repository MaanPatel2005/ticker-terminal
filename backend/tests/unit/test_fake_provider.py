"""The made-up data source used by end-to-end tests (DATA_PROVIDER=fake)."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.api import deps
from app.core.config import get_settings
from app.providers.fake_provider import FakeDataProvider, FakeEconProvider, base_price, price_at
from app.schemas.market import SymbolInfo

APPLE = SymbolInfo(symbol="AAPL", name="Apple Inc.", type="stock", category="Technology")
FUND = SymbolInfo(symbol="SPY", name="SPDR S&P 500", type="etf", category="Large Blend")


def test_prices_are_stable_per_symbol_and_differ_between_symbols() -> None:
    assert base_price("AAPL") == base_price("AAPL")
    assert base_price("AAPL") != base_price("MSFT")
    assert 20 <= base_price("AAPL") <= 520
    assert base_price("^VIX") == 16.0
    moment = datetime(2026, 3, 2, 15, tzinfo=UTC)
    assert price_at("AAPL", moment) == price_at("AAPL", moment)
    # The wave stays within a few percent of the base price.
    assert abs(price_at("AAPL", moment) / base_price("AAPL") - 1) < 0.04


def test_quote_is_consistent_and_counts_as_a_current_trade() -> None:
    quote = FakeDataProvider().get_quote("AAPL")
    assert quote.source == "fake"
    assert quote.previous_close is not None and quote.change is not None
    assert quote.change == pytest.approx(quote.price - quote.previous_close, abs=0.011)
    assert quote.day_low <= quote.price <= quote.day_high  # type: ignore[operator]
    assert quote.traded_at is not None
    assert datetime.now(UTC) - quote.traded_at < timedelta(seconds=5)


def test_history_and_daily_bars_are_ordered_and_sized() -> None:
    provider = FakeDataProvider()
    bars = provider.get_history("AAPL", "1d", period="1y")
    assert 200 < len(bars) < 400
    assert [b.time for b in bars] == sorted(b.time for b in bars)
    assert all(b.low <= min(b.open, b.close) and b.high >= max(b.open, b.close) for b in bars)
    start = datetime.now(UTC) - timedelta(days=10)
    assert len(provider.get_history("AAPL", "1h", start=start)) == 240
    daily = provider.get_daily_bars(["AAPL", "MSFT"], "1y")
    assert (
        set(daily) == {"AAPL", "MSFT"} and len(daily["AAPL"]) == 252
    )  # trading sessions, not calendar days


def test_company_data_covers_stocks_and_funds() -> None:
    provider = FakeDataProvider()
    stock = provider.get_profile(APPLE)
    assert stock.sector == "Technology" and stock.stats.expense_ratio is None
    fund = provider.get_profile(FUND)
    assert fund.category == "Large Blend" and fund.stats.expense_ratio is not None
    statement = provider.get_financials(APPLE, "income", "annual")
    assert len(statement.periods) == 4
    assert all(len(row.values) == 4 for row in statement.rows)
    assert set(provider.get_fundamentals(["AAPL"])["AAPL"]) >= {"market_cap", "pe_ratio"}
    news = provider.get_news("AAPL", 3)
    assert len(news) == 3 and "AAPL" in news[0].headline


def test_econ_series_cover_the_requested_range() -> None:
    start = date.today() - timedelta(days=60)
    daily = FakeEconProvider().get_series("DGS10", start)
    monthly = FakeEconProvider().get_series("CPIAUCSL", start)
    assert all(p.date.weekday() < 5 for p in daily)
    assert 35 < len(daily) <= 45
    assert len(monthly) == 3


def test_fake_mode_replaces_every_network_source(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_PROVIDER", "fake")
    monkeypatch.setenv("FINNHUB_API_KEY", "dummy")
    monkeypatch.setenv("SEC_USER_AGENT", "Example example@example.com")
    caches = [
        get_settings,
        deps._fake,
        deps._yfinance,
        deps._finnhub,
        deps.get_company_service,
        deps.get_econ_service,
    ]
    for fn in caches:
        fn.cache_clear()
    try:
        assert isinstance(deps._yfinance(), FakeDataProvider)
        assert deps._finnhub() is None
        financials = deps.get_company_service()._financials
        assert all(isinstance(p, FakeDataProvider) for p in financials)
        econ = deps.get_econ_service()._providers
        assert all(isinstance(p, FakeEconProvider) for p in econ)
    finally:
        monkeypatch.undo()
        for fn in caches:
            fn.cache_clear()
