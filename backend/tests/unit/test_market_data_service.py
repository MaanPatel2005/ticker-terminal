from datetime import datetime, timedelta

import pytest

from app.core.cache import TTLCache
from app.providers.base import ProviderError
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.ranges import MARKET_TZ, RANGES
from tests.fakes import FIXED_NOW, FakeProvider, directory, make_bars


def make_service(*providers: FakeProvider) -> MarketDataService:
    return MarketDataService(list(providers), directory(), TTLCache(), clock=lambda: FIXED_NOW)


def test_quote_adds_company_name_and_normalizes_symbol() -> None:
    quote = make_service(FakeProvider()).quote("brk-b")
    assert quote.symbol == "BRK.B"
    assert quote.name == "Berkshire Hathaway"


def test_unknown_symbol_raises_without_calling_provider() -> None:
    provider = FakeProvider()
    with pytest.raises(SymbolNotFound):
        make_service(provider).quote("ZZZZ")
    assert provider.quote_calls == []


def test_quotes_are_cached() -> None:
    provider = FakeProvider()
    service = make_service(provider)
    service.quote("AAPL")
    service.quote("AAPL")
    assert provider.quote_calls == ["AAPL"]


def test_falls_back_to_second_provider() -> None:
    primary = FakeProvider("primary", fail=True)
    backup = FakeProvider("backup", price=42)
    quote = make_service(primary, backup).quote("AAPL")
    assert quote.source == "backup"
    assert quote.price == 42


def test_raises_provider_error_when_all_fail() -> None:
    with pytest.raises(ProviderError, match="a is down.*b is down"):
        make_service(FakeProvider("a", fail=True), FakeProvider("b", fail=True)).quote("AAPL")


def test_batch_quotes_skip_unknown_and_failing_symbols() -> None:
    quotes = make_service(FakeProvider()).quotes(["AAPL", "ZZZZ", "MSFT"])
    assert [q.symbol for q in quotes] == ["AAPL", "MSFT"]


def test_history_attaches_requested_indicators() -> None:
    provider = FakeProvider()
    provider.bars = make_bars(
        [float(i) for i in range(30)], int(FIXED_NOW.timestamp()) - 30 * 86400
    )
    history = make_service(provider).history("AAPL", "3M", ["sma20", "rsi"])
    assert len(history.bars) == 30
    assert set(history.indicators) == {"sma20", "rsi"}
    assert len(history.indicators["sma20"]) == 11  # 30 bars - 19 warm-up bars
    assert history.source == "fake"


def test_daily_history_fetches_warmup_and_trims_it() -> None:
    provider = FakeProvider()
    # FIXED_NOW is June 15 (market time); 3M shows from midnight ET on March 15.
    visible_from = datetime(2026, 3, 15, tzinfo=MARKET_TZ)
    before = make_bars([1.0] * 10, int((visible_from - timedelta(days=20)).timestamp()))
    inside = make_bars([2.0] * 5, int(visible_from.timestamp()))  # first bar AT the cutoff
    provider.bars = before + inside

    history = make_service(provider).history("AAPL", "3M", ["sma20"])

    call = provider.history_calls[0]
    assert call["start"] == visible_from - timedelta(days=RANGES["3M"].warmup_days)
    assert call["interval"] == "1d"
    assert len(history.bars) == 5  # the bar stamped at midnight ET on day one is kept
    assert all(p.time >= int(visible_from.timestamp()) for p in history.indicators["sma20"])


def test_intraday_1d_fetches_extra_sessions_and_shows_only_the_last() -> None:
    provider = FakeProvider()
    day1 = int(datetime(2026, 6, 12, 9, 30, tzinfo=MARKET_TZ).timestamp())
    day2 = int(datetime(2026, 6, 15, 9, 30, tzinfo=MARKET_TZ).timestamp())
    provider.bars = make_bars([float(i) for i in range(250)], day1, step=300)[:78] + make_bars(
        [100.0] * 78, day2, step=300
    )

    history = make_service(provider).history("AAPL", "1D", ["sma20"])

    assert provider.history_calls[0]["period"] == "5d"
    assert provider.history_calls[0]["start"] is None
    assert len(history.bars) == 78
    assert history.bars[0].time == day2
    # SMA 20 has a value on the very first visible bar thanks to the earlier session.
    assert history.indicators["sma20"][0].time == day2


def test_sma200_has_values_on_intraday_ranges() -> None:
    provider = FakeProvider()
    start = int(datetime(2026, 6, 10, 9, 30, tzinfo=MARKET_TZ).timestamp())
    # 4 sessions of 78 five-minute bars = 312 bars, plenty for SMA 200
    bars = []
    for day in range(4):
        bars += make_bars([50.0] * 78, start + day * 86400, step=300)
    provider.bars = bars

    history = make_service(provider).history("AAPL", "1D", ["sma200"])

    assert len(history.bars) == 78
    assert len(history.indicators["sma200"]) == 78


def test_history_served_stale_when_provider_goes_down() -> None:
    provider = FakeProvider()
    service = make_service(provider)
    service.history("AAPL", "1D", [])
    provider.fail = True
    service._cache._entries[("history", "AAPL", "1D")].stored_at -= 3600  # expire it

    history = service.history("AAPL", "1D", [])

    assert history.stale is True
    assert len(history.bars) == 3


def test_requires_a_provider() -> None:
    with pytest.raises(ValueError):
        MarketDataService([], directory())


def test_failed_refresh_keeps_serving_the_last_good_chart() -> None:
    provider = FakeProvider()
    service = make_service(provider)
    first = service.history("AAPL", "3M", [])
    provider.fail = True  # e.g. yfinance now raises on an empty answer
    service._cache._entries[("history", "AAPL", "3M")].stored_at -= 7200

    again = service.history("AAPL", "3M", [])

    assert again.bars == first.bars
    assert again.stale is True
