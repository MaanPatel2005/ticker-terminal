from datetime import UTC, datetime
from typing import Any

import httpx
import pandas as pd
import pytest
import respx

from app.providers import yfinance_provider
from app.providers.base import ProviderError
from app.providers.finnhub_provider import BASE_URL, FinnhubProvider
from app.providers.yfinance_provider import (
    YFinanceProvider,
    news_from_yahoo,
    profile_from_info,
    statement_from_frame,
)
from app.schemas.market import SymbolInfo
from tests.fakes import SYMBOLS

AAPL = SYMBOLS[0]
SPY = SymbolInfo(symbol="SPY", name="SPDR S&P 500", type="etf", category="Broad market")


# ---------------------------------------------------------------- yfinance
def test_profile_from_info_for_a_stock() -> None:
    profile = profile_from_info(
        AAPL,
        {
            "longName": "Apple Inc.",
            "sector": "Technology",
            "industry": "Consumer Electronics",
            "fullTimeEmployees": 167000,
            "city": "Cupertino",
            "state": "CA",
            "country": "United States",
            "trailingPE": 38.1,
            "dividendYield": 0.33,
            "averageVolume": 44_000_000,
            "netExpenseRatio": 0.5,  # ignored for stocks
        },
    )
    assert profile.headquarters == "Cupertino, CA, United States"
    assert profile.employees == 167000
    assert profile.stats.pe_ratio == 38.1
    assert profile.stats.dividend_yield == 0.33
    assert profile.stats.expense_ratio is None


def test_profile_from_info_for_an_etf() -> None:
    profile = profile_from_info(
        SPY,
        {
            "shortName": "SPY",
            "category": "Large Blend",
            "netExpenseRatio": 0.0945,
            "totalAssets": 7.8e11,
            "beta3Year": 0.97,
            "sector": "ignored",
        },
    )
    assert profile.type == "etf"
    assert profile.sector is None
    assert profile.category == "Large Blend"
    assert profile.stats.expense_ratio == 0.0945
    assert profile.stats.beta == 0.97


def test_news_from_yahoo_handles_both_shapes() -> None:
    items = news_from_yahoo(
        [
            {
                "id": "a",
                "content": {
                    "id": "a",
                    "title": " New shape ",
                    "pubDate": "2026-06-15T13:00:00Z",
                    "provider": {"displayName": "Reuters"},
                    "canonicalUrl": {"url": "https://example.com/a"},
                    "summary": "Short summary",
                },
            },
            {
                "uuid": "b",
                "title": "Old shape",
                "publisher": "AP",
                "link": "https://example.com/b",
                "providerPublishTime": 1781528400,
            },
            {"content": {"title": "No date", "canonicalUrl": {"url": "https://x.com"}}},
            {
                "content": {
                    "title": "Bad link",
                    "pubDate": "2026-06-15T13:00:00Z",
                    "link": "javascript:alert(1)",
                }
            },
        ]
    )
    assert [i.headline for i in items] == ["New shape", "Old shape"]
    assert items[0].source == "Reuters"
    assert items[0].published_at == datetime(2026, 6, 15, 13, tzinfo=UTC)
    assert items[1].source == "AP"


def test_statement_from_frame_maps_rows_and_derives() -> None:
    cols = [pd.Timestamp("2024-09-30"), pd.Timestamp("2025-09-30"), pd.Timestamp("2026-09-30")]
    frame = pd.DataFrame(
        {
            cols[0]: [float("nan"), float("nan")],  # an empty year yfinance sometimes returns
            cols[1]: [100.0, -30.0],
            cols[2]: [120.0, float("nan")],
        },
        index=["Operating Cash Flow", "Capital Expenditure"],
    )
    ends, rows = statement_from_frame(frame, "cashflow", 5)
    by_key = {r.key: r.values for r in rows}
    assert [e.isoformat() for e in ends] == [
        "2026-09-30",
        "2025-09-30",
    ]  # newest first, empty dropped
    assert by_key["operating_cash_flow"] == [120, 100]
    assert by_key["capex"] == [None, -30]
    assert by_key["free_cash_flow"] == [None, 70]
    assert "dividends_paid" not in by_key  # no data at all, so the row is hidden


class FakeFunds:
    fund_operations = pd.DataFrame(
        {"VOO": [0.0003], "Category Average": [0.004]}, index=["Annual Report Expense Ratio"]
    )


class BrokenFunds:
    @property
    def fund_operations(self) -> pd.DataFrame:
        raise RuntimeError("no fund data")


class FakeTicker:
    info: dict[str, Any] = {}
    news: list[dict[str, Any]] = []
    news_counts: list[int] = []
    funds_data: Any = FakeFunds()
    income_stmt = pd.DataFrame()
    error: Exception | None = None

    def __init__(self, symbol: str) -> None:
        if FakeTicker.error:
            raise FakeTicker.error

    def get_news(self, count: int = 10) -> list[dict[str, Any]]:
        FakeTicker.news_counts.append(count)
        return FakeTicker.news[:count]


@pytest.fixture
def fake_yf(monkeypatch: pytest.MonkeyPatch) -> type[FakeTicker]:
    FakeTicker.error = None
    FakeTicker.info = {}
    FakeTicker.news = []
    FakeTicker.news_counts = []
    FakeTicker.funds_data = FakeFunds()
    FakeTicker.income_stmt = pd.DataFrame()
    monkeypatch.setattr(yfinance_provider.yf, "Ticker", FakeTicker)
    return FakeTicker


def test_yfinance_profile_and_errors(fake_yf: type[FakeTicker]) -> None:
    fake_yf.info = {"longName": "Apple Inc."}
    assert YFinanceProvider().get_profile(AAPL).name == "Apple Inc."
    fake_yf.info = {}
    with pytest.raises(ProviderError, match="no profile"):
        YFinanceProvider().get_profile(AAPL)
    fake_yf.error = RuntimeError("Yahoo is down")
    with pytest.raises(ProviderError):
        YFinanceProvider().get_profile(AAPL)


def test_yfinance_financials(fake_yf: type[FakeTicker]) -> None:
    with pytest.raises(ProviderError, match="no income_stmt"):
        YFinanceProvider().get_financials(AAPL, "income", "annual")
    fake_yf.income_stmt = pd.DataFrame(
        {pd.Timestamp("2026-09-30"): [400.0]}, index=["Total Revenue"]
    )
    result = YFinanceProvider().get_financials(AAPL, "income", "annual")
    assert result.periods[0].label == "Sep 2026"
    assert result.rows[0].values == [400]


def test_yfinance_news(fake_yf: type[FakeTicker]) -> None:
    with pytest.raises(ProviderError, match="no news"):
        YFinanceProvider().get_news("AAPL", 5)
    fake_yf.news = [
        {"title": f"H{i}", "link": f"https://e.com/{i}", "providerPublishTime": 1781528400 + i}
        for i in range(3)
    ]
    fake_yf.news = fake_yf.news * 10  # 30 items available
    assert len(YFinanceProvider().get_news("AAPL", 20)) == 20
    assert fake_yf.news_counts[-1] == 20  # regression: `.news` only ever asked for 10
    fake_yf.error = RuntimeError("YAHOO! FINANCE IS CURRENTLY DOWN!")
    with pytest.raises(ProviderError):
        YFinanceProvider().get_news("AAPL", 5)


# ---------------------------------------------------------------- finnhub
@respx.mock
def test_finnhub_profile() -> None:
    respx.get(f"{BASE_URL}/stock/profile2").mock(
        return_value=httpx.Response(
            200,
            json={
                "name": "Apple Inc",
                "finnhubIndustry": "Technology",
                "weburl": "https://apple.com",
            },
        )
    )
    profile = FinnhubProvider("k").get_profile(AAPL)
    assert profile.industry == "Technology"
    assert profile.source == "finnhub"


@respx.mock
def test_finnhub_profile_missing() -> None:
    respx.get(f"{BASE_URL}/stock/profile2").mock(return_value=httpx.Response(200, json={}))
    with pytest.raises(ProviderError):
        FinnhubProvider("k").get_profile(AAPL)


@respx.mock
def test_finnhub_company_and_market_news() -> None:
    item = {
        "id": 1,
        "headline": "Apple news",
        "source": "Reuters",
        "url": "https://e.com/1",
        "datetime": 1781528400,
        "summary": "s",
    }
    company = respx.get(f"{BASE_URL}/company-news").mock(
        return_value=httpx.Response(200, json=[item, {"bad": True}])
    )
    market = respx.get(f"{BASE_URL}/news").mock(return_value=httpx.Response(200, json=[item]))

    assert FinnhubProvider("k").get_news("AAPL", 10)[0].headline == "Apple news"
    assert company.calls.last.request.url.params["symbol"] == "AAPL"
    assert len(FinnhubProvider("k").get_news(None, 10)) == 1
    assert market.calls.last.request.url.params["category"] == "general"


@respx.mock
def test_finnhub_empty_news_is_an_error() -> None:
    respx.get(f"{BASE_URL}/news").mock(return_value=httpx.Response(200, json=[]))
    with pytest.raises(ProviderError, match="no news"):
        FinnhubProvider("k").get_news(None, 10)


def test_etf_yield_and_expense_ratio_fallbacks() -> None:
    # VOO-style: no percent fields, only the fractional `yield` and fund data.
    profile = profile_from_info(
        SPY, {"longName": "VOO", "yield": 0.011}, fund_expense_fraction=0.0003
    )
    assert profile.stats.dividend_yield == pytest.approx(1.1)
    assert profile.stats.expense_ratio == pytest.approx(0.03)


def test_get_profile_reads_fund_data_only_when_needed(fake_yf: type[FakeTicker]) -> None:
    fake_yf.info = {"longName": "Vanguard S&P 500 ETF"}
    assert YFinanceProvider().get_profile(SPY).stats.expense_ratio == pytest.approx(0.03)

    fake_yf.funds_data = BrokenFunds()  # fund data failing must not lose the profile
    profile = YFinanceProvider().get_profile(SPY)
    assert profile.name == "Vanguard S&P 500 ETF"
    assert profile.stats.expense_ratio is None


def test_yfinance_fundamentals(fake_yf: type[FakeTicker]) -> None:
    fake_yf.info = {"marketCap": 3e12, "trailingPE": 30.0, "dividendYield": 0.5, "beta": 1.2}
    data = YFinanceProvider().get_fundamentals(["AAPL", "MSFT"])
    assert data["AAPL"]["market_cap"] == 3e12
    assert data["MSFT"]["dividend_yield"] == 0.5
    assert data["AAPL"]["forward_pe"] is None


def test_yfinance_fundamentals_failures(fake_yf: type[FakeTicker]) -> None:
    fake_yf.info = {}
    with pytest.raises(ProviderError, match="no fundamentals"):
        YFinanceProvider().get_fundamentals(["AAPL"])
    fake_yf.error = RuntimeError("rate limited")
    with pytest.raises(ProviderError):
        YFinanceProvider().get_fundamentals(["AAPL"])


def test_yfinance_fundamentals_retry_failures_once(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: rate-limited requests left ~95 of 503 stocks without fundamentals.
    attempts: dict[str, int] = {}

    class Flaky:
        def __init__(self, symbol: str) -> None:
            self.symbol = symbol

        @property
        def info(self) -> dict[str, Any]:
            attempts[self.symbol] = attempts.get(self.symbol, 0) + 1
            if self.symbol == "MSFT" and attempts[self.symbol] == 1:
                raise RuntimeError("Too Many Requests")
            if self.symbol == "GONE":
                raise RuntimeError("Too Many Requests")
            return {"marketCap": 1e12}

    monkeypatch.setattr(yfinance_provider.yf, "Ticker", Flaky)
    data = YFinanceProvider().get_fundamentals(["AAPL", "MSFT", "GONE"])
    assert sorted(data) == ["AAPL", "MSFT"]
    assert attempts == {"AAPL": 1, "MSFT": 2, "GONE": 2}
