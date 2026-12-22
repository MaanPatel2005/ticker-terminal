from datetime import timedelta

import pytest

from app.core.cache import TTLCache
from app.providers.base import ProviderError
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.ranges import DAILY_WARMUP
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
    visible_from = FIXED_NOW - timedelta(days=92)
    # 10 bars before the visible window and 5 inside it
    before = make_bars([1.0] * 10, int((visible_from - timedelta(days=20)).timestamp()))
    inside = make_bars([2.0] * 5, int((visible_from + timedelta(days=1)).timestamp()))
    provider.bars = before + inside

    history = make_service(provider).history("AAPL", "3M", ["sma20"])

    call = provider.history_calls[0]
    assert call["start"] == visible_from - timedelta(days=DAILY_WARMUP)
    assert call["interval"] == "1d"
    assert len(history.bars) == 5
    assert all(p.time >= int(visible_from.timestamp()) for p in history.indicators["sma20"])


def test_intraday_history_uses_period() -> None:
    provider = FakeProvider()
    make_service(provider).history("AAPL", "1D", [])
    assert provider.history_calls[0]["period"] == "1d"
    assert provider.history_calls[0]["start"] is None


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
