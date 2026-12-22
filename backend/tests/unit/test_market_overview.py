from datetime import UTC, datetime

import pytest

from app.core.cache import TTLCache
from app.providers.base import ProviderError
from app.schemas.market import Bar, Quote
from app.services.market_overview import (
    INDICES,
    SECTORS,
    MarketOverviewService,
    build_snapshot,
    period_returns,
)
from app.services.ranges import MARKET_TZ
from app.services.symbols import SymbolDirectory
from tests.fakes import FIXED_NOW, SYMBOLS, directory


def daily(closes: list[float], start: datetime, volume: int = 100) -> list[Bar]:
    return [
        Bar(time=int(start.timestamp()) + i * 86400, open=c, high=c, low=c, close=c, volume=volume)
        for i, c in enumerate(closes)
    ]


def test_period_returns() -> None:
    # 25 daily bars, Dec 8 2025 -> Jan 1 2026; the last 2025 close is 124.
    bars = daily([100.0 + i for i in range(25)], datetime(2025, 12, 8, tzinfo=MARKET_TZ))
    returns = period_returns(bars)
    assert returns["1D"] == pytest.approx((124 / 123 - 1) * 100)
    assert returns["1W"] == pytest.approx((124 / 119 - 1) * 100)
    assert returns["1M"] == pytest.approx((124 / 103 - 1) * 100)
    # YTD compares with the last close of the prior year (Dec 31 = 123), not the first of this one.
    assert returns["YTD"] == pytest.approx((124 / 123 - 1) * 100)


def test_ytd_baseline_when_the_prior_year_ended_on_a_weekend() -> None:
    # Dec 2023 ended on a Friday (Dec 29). On Dec 30, 2024 the baseline is that close.
    friday = datetime(2023, 12, 29, tzinfo=MARKET_TZ)
    bars = daily([50.0], friday) + daily([55.0], datetime(2024, 12, 30, tzinfo=MARKET_TZ))
    assert period_returns(bars)["YTD"] == pytest.approx(10)


def test_period_returns_with_short_history() -> None:
    returns = period_returns(daily([10.0, 11.0], datetime(2026, 6, 1, tzinfo=MARKET_TZ)))
    assert returns["1W"] is None
    assert returns["YTD"] is None


def test_build_snapshot_ranks_moves_and_counts_breadth() -> None:
    start = datetime(2026, 6, 11, tzinfo=MARKET_TZ)
    bars = {
        "AAPL": daily([100, 110], start, volume=50),  # +10%
        "AMZN": daily([100, 95], start, volume=500),  # -5%
        "MSFT": daily([100, 100], start, volume=10),  # flat
        "SPY": daily(
            [100, 101], start
        ),  # ETF: ignored (not in this fake universe? it is, but fine)
        "ZZZZ": daily([1, 2], start),  # unknown symbol: ignored
        "A": daily([5], start),  # one bar: ignored
    }
    snap = build_snapshot(bars, directory(), FIXED_NOW)

    assert snap.gainers[0].symbol == "AAPL"
    assert snap.gainers[0].change_percent == pytest.approx(10)
    assert [m.symbol for m in snap.losers] == ["AMZN"]
    assert snap.most_active[0].symbol == "AMZN"
    assert snap.breadth.model_dump() == {"advancers": 2, "decliners": 1, "unchanged": 1}
    assert snap.session_date.isoformat() == "2026-06-12"
    assert len(snap.stocks) == 4


def test_build_snapshot_without_data_fails() -> None:
    with pytest.raises(ProviderError):
        build_snapshot({}, directory(), FIXED_NOW)


class FakeBatchProvider:
    name = "fake"

    def __init__(self) -> None:
        self.fail_symbols: set[str] = set()
        self.calls: list[str] = []

    def get_quote(self, symbol: str) -> Quote:
        if symbol in self.fail_symbols:
            raise ProviderError("down")
        return Quote(
            symbol=symbol, price=100, change=1, change_percent=1, as_of=FIXED_NOW, source="fake"
        )

    def get_daily_bars(self, symbols: list[str], period: str) -> dict[str, list[Bar]]:
        self.calls.append(period)
        start = datetime(2026, 6, 1, tzinfo=UTC)
        return {s: daily([100.0 + i for i in range(10)], start) for s in symbols}


def service(provider: FakeBatchProvider) -> MarketOverviewService:
    return MarketOverviewService(
        [provider],
        SymbolDirectory(SYMBOLS),
        TTLCache(),
        clock=lambda: FIXED_NOW,
        run_in_background=lambda task: task(),
    )


def test_indices_have_names_and_skip_failures() -> None:
    provider = FakeBatchProvider()
    provider.fail_symbols = {"^RUT"}
    quotes = service(provider).indices()
    assert [q.symbol for q in quotes] == [s for s in INDICES if s != "^RUT"]
    assert quotes[0].name == "S&P 500"


def test_indices_all_failing_is_an_error() -> None:
    provider = FakeBatchProvider()
    provider.fail_symbols = set(INDICES)
    with pytest.raises(ProviderError):
        service(provider).indices()


def test_sectors_cover_all_eleven_and_are_cached() -> None:
    provider = FakeBatchProvider()
    s = service(provider)
    sectors = s.sectors()
    s.sectors()
    assert [x.symbol for x in sectors] == list(SECTORS)
    assert sectors[0].returns["1D"] == pytest.approx((109 / 108 - 1) * 100)
    assert provider.calls == ["2y"]  # two years so the YTD baseline is always included


def test_snapshot_uses_only_stocks() -> None:
    provider = FakeBatchProvider()
    snap = service(provider).snapshot()
    assert {m.symbol for m in snap.stocks} == {"AAPL", "AMZN", "A", "BRK.B", "MSFT"}
    assert snap.refreshing is False
    assert provider.calls == ["5d"]


def test_status_uses_the_clock() -> None:
    assert service(FakeBatchProvider()).status().now == FIXED_NOW
