from typing import Any

import pandas as pd
import pytest

from app.providers import yfinance_provider
from app.providers.base import ProviderError
from app.providers.yfinance_provider import YFinanceProvider


def frame(tickers: dict[str, list[float]], tz: str | None = "America/New_York") -> pd.DataFrame:
    index = pd.DatetimeIndex(["2026-06-11", "2026-06-12"], tz=tz)
    data = {}
    for t, closes in tickers.items():
        for field in ("Open", "High", "Low", "Close"):
            data[(t, field)] = closes
        data[(t, "Volume")] = [10, 20]
    return pd.DataFrame(data, index=index)


def test_daily_bars_maps_symbols_back(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_download(tickers: list[str], **kwargs: Any) -> pd.DataFrame:
        captured["tickers"] = tickers
        return frame({"BRK-B": [400.0, 401.0], "AAPL": [float("nan"), 200.0]})

    monkeypatch.setattr(yfinance_provider.yf, "download", fake_download)
    bars = YFinanceProvider().get_daily_bars(["BRK.B", "AAPL", "MISSING"], "5d")

    assert captured["tickers"] == ["BRK-B", "AAPL", "MISSING"]
    assert [b.close for b in bars["BRK.B"]] == [400, 401]
    assert len(bars["AAPL"]) == 1  # NaN row skipped
    assert "MISSING" not in bars


@pytest.mark.parametrize(
    "result",
    [RuntimeError("Yahoo down"), pd.DataFrame(), frame({"AAPL": [float("nan")] * 2})],
)
def test_daily_bars_errors(monkeypatch: pytest.MonkeyPatch, result: Any) -> None:
    def fake_download(tickers: list[str], **kwargs: Any) -> pd.DataFrame:
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(yfinance_provider.yf, "download", fake_download)
    with pytest.raises(ProviderError):
        YFinanceProvider().get_daily_bars(["AAPL"], "5d")


def test_naive_dates_are_treated_as_new_york_midnight(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: a naive midnight was read as UTC, so Monday's bar showed up as Sunday.
    from app.services.ranges import market_date

    monkeypatch.setattr(
        yfinance_provider.yf, "download", lambda *a, **k: frame({"AAPL": [1.0, 2.0]}, tz=None)
    )
    bars = YFinanceProvider().get_daily_bars(["AAPL"], "5d")
    assert [market_date(b.time).isoformat() for b in bars["AAPL"]] == ["2026-06-11", "2026-06-12"]


def test_batch_downloads_never_overlap(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: yf.download shares one result buffer, so two concurrent batches
    # (sectors + snapshot on the Market page) could mix results.
    import threading
    import time

    active, peak = 0, 0
    guard = threading.Lock()

    def slow_download(tickers: list[str], **kwargs: Any) -> pd.DataFrame:
        nonlocal active, peak
        with guard:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with guard:
            active -= 1
        return frame({t: [1.0, 2.0] for t in tickers})

    monkeypatch.setattr(yfinance_provider.yf, "download", slow_download)
    provider = YFinanceProvider()
    results: dict[str, Any] = {}
    threads = [
        threading.Thread(target=lambda n=n: results.update({n: provider.get_daily_bars([n], "5d")}))
        for n in ("XLK", "AAPL", "MSFT")
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert peak == 1
    assert {n: list(r) for n, r in results.items()} == {
        "XLK": ["XLK"],
        "AAPL": ["AAPL"],
        "MSFT": ["MSFT"],
    }
