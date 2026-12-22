from datetime import UTC, datetime
from typing import Any

import httpx
import pandas as pd
import pytest
import respx

from app.providers import yfinance_provider
from app.providers.base import ProviderError
from app.providers.finnhub_provider import BASE_URL, FinnhubProvider
from app.providers.yfinance_provider import YFinanceProvider, to_yahoo_symbol


# ---------------------------------------------------------------- yfinance
class FakeTicker:
    fast_info: dict[str, Any] = {}
    history_metadata: dict[str, Any] = {}
    frame = pd.DataFrame()
    error: Exception | None = None
    last_symbol = ""
    last_kwargs: dict[str, Any] = {}

    def __init__(self, symbol: str) -> None:
        FakeTicker.last_symbol = symbol
        if FakeTicker.error:
            raise FakeTicker.error

    def history(self, **kwargs: Any) -> pd.DataFrame:
        FakeTicker.last_kwargs = kwargs
        return FakeTicker.frame


@pytest.fixture
def fake_yf(monkeypatch: pytest.MonkeyPatch) -> type[FakeTicker]:
    FakeTicker.error = None
    monkeypatch.setattr(yfinance_provider.yf, "Ticker", FakeTicker)
    return FakeTicker


def test_to_yahoo_symbol() -> None:
    assert to_yahoo_symbol("BRK.B") == "BRK-B"
    assert to_yahoo_symbol("AAPL") == "AAPL"


def test_yfinance_quote(fake_yf: type[FakeTicker]) -> None:
    fake_yf.fast_info = {
        "lastPrice": 110.0,
        "regularMarketPreviousClose": 100.0,
        "previousClose": 104.0,  # includes after-hours trades; must not be used
        "open": 101.0,
        "dayHigh": 111.0,
        "dayLow": 99.0,
        "lastVolume": 5000.0,
        "marketCap": float("nan"),
        "currency": "USD",
    }
    fake_yf.history_metadata = {"regularMarketTime": 1781553600}
    quote = YFinanceProvider().get_quote("BRK.B")

    assert fake_yf.last_symbol == "BRK-B"
    assert quote.as_of == datetime.fromtimestamp(1781553600, UTC)  # last trade, not fetch time
    assert quote.price == 110
    assert quote.change == pytest.approx(10)
    assert quote.change_percent == pytest.approx(10)
    assert quote.volume == 5000
    assert quote.market_cap is None  # NaN becomes None


def test_yfinance_previous_close_falls_back_when_regular_close_missing(
    fake_yf: type[FakeTicker],
) -> None:
    fake_yf.fast_info = {"lastPrice": 110.0, "previousClose": 100.0}
    assert YFinanceProvider().get_quote("AAPL").previous_close == 100


def test_yfinance_quote_falls_back_to_now_without_trade_time(fake_yf: type[FakeTicker]) -> None:
    fake_yf.fast_info = {"lastPrice": 10.0, "previousClose": 10.0}
    fake_yf.history_metadata = {}
    before = datetime.now(UTC)
    assert YFinanceProvider().get_quote("AAPL").as_of >= before


def test_yfinance_quote_without_price_is_an_error(fake_yf: type[FakeTicker]) -> None:
    fake_yf.fast_info = {"lastPrice": None}
    with pytest.raises(ProviderError):
        YFinanceProvider().get_quote("AAPL")


def test_yfinance_exceptions_become_provider_errors(fake_yf: type[FakeTicker]) -> None:
    fake_yf.error = RuntimeError("yahoo changed something")
    with pytest.raises(ProviderError):
        YFinanceProvider().get_quote("AAPL")
    with pytest.raises(ProviderError):
        YFinanceProvider().get_history("AAPL", "1d", period="5d")


def test_yfinance_history_converts_frame_to_bars(fake_yf: type[FakeTicker]) -> None:
    index = pd.DatetimeIndex(
        ["2026-06-01 09:30", "2026-06-01 09:35", "2026-06-01 09:40"], tz="America/New_York"
    )
    fake_yf.frame = pd.DataFrame(
        {
            "Open": [1.0, 2.0, 3.0],
            "High": [1.5, 2.5, 3.5],
            "Low": [0.5, 1.5, 2.5],
            "Close": [1.2, float("nan"), 3.2],
            "Volume": [10, 20, 30],
        },
        index=index,
    )
    bars = YFinanceProvider().get_history("AAPL", "5m", period="1d")

    assert fake_yf.last_kwargs["period"] == "1d"
    assert fake_yf.last_kwargs["raise_errors"] is True
    assert len(bars) == 2  # the NaN row is dropped
    assert bars[0].time == int(index[0].timestamp())
    assert bars[1].close == 3.2


def test_yfinance_history_with_start(fake_yf: type[FakeTicker]) -> None:
    fake_yf.frame = pd.DataFrame(
        {"Open": [1.0], "High": [1.0], "Low": [1.0], "Close": [1.0], "Volume": [1]},
        index=pd.DatetimeIndex(["2026-01-02"], tz="America/New_York"),
    )
    YFinanceProvider().get_history("AAPL", "1d", start=datetime(2026, 1, 2, tzinfo=UTC))
    assert fake_yf.last_kwargs["start"] == "2026-01-02"


def test_yfinance_empty_history_is_an_error(fake_yf: type[FakeTicker]) -> None:
    # Regression: an empty "success" used to overwrite the last good cached chart.
    fake_yf.frame = pd.DataFrame()
    with pytest.raises(ProviderError, match="no bars"):
        YFinanceProvider().get_history("AAPL", "1d", period="5d")


def test_yfinance_history_requires_period_or_start(fake_yf: type[FakeTicker]) -> None:
    with pytest.raises(ValueError):
        YFinanceProvider().get_history("AAPL", "1d")


# ---------------------------------------------------------------- finnhub
@respx.mock
def test_finnhub_quote_sends_key_in_header() -> None:
    route = respx.get(f"{BASE_URL}/quote").mock(
        return_value=httpx.Response(
            200,
            json={
                "c": 150,
                "d": 2,
                "dp": 1.35,
                "h": 151,
                "l": 148,
                "o": 149,
                "pc": 148,
                "t": 1781539200,
            },
        )
    )
    quote = FinnhubProvider("secret").get_quote("AAPL")

    request = route.calls.last.request
    assert request.headers["X-Finnhub-Token"] == "secret"
    assert "secret" not in str(request.url)
    assert quote.price == 150
    assert quote.change_percent == 1.35
    assert quote.source == "finnhub"


@respx.mock
@pytest.mark.parametrize(
    ("status", "body", "message"),
    [(429, {}, "rate limit"), (500, {}, "HTTP 500"), (200, {"c": 0}, "no price")],
)
def test_finnhub_errors(status: int, body: dict[str, Any], message: str) -> None:
    respx.get(f"{BASE_URL}/quote").mock(return_value=httpx.Response(status, json=body))
    with pytest.raises(ProviderError, match=message):
        FinnhubProvider("k").get_quote("AAPL")


@respx.mock
def test_finnhub_network_error() -> None:
    respx.get(f"{BASE_URL}/quote").mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(ProviderError):
        FinnhubProvider("k").get_quote("AAPL")


def test_finnhub_history_is_not_available_on_free_tier() -> None:
    with pytest.raises(ProviderError, match="paid"):
        FinnhubProvider("k").get_history("AAPL", "1d", period="1d")
