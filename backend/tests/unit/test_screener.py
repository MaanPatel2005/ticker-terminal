from collections.abc import Callable
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import ScreenerRow
from app.providers.base import ProviderError
from app.schemas.market import Bar
from app.schemas.screener import Range, SavedScreenIn, ScreenerFilters, ScreenerQuery
from app.services.ranges import MARKET_TZ
from app.services.screener import ScreenerService, price_stats
from app.services.trading import NotFound
from tests.fakes import FIXED_NOW, directory, memory_sessions


def daily(closes: list[float], start: datetime, volume: int = 1000) -> list[Bar]:
    return [
        Bar(
            time=int((start + timedelta(days=i)).timestamp()),
            open=c,
            high=c + 1,
            low=c - 1,
            close=c,
            volume=volume,
        )
        for i, c in enumerate(closes)
    ]


def test_price_stats() -> None:
    # 300 daily bars from 2025-09-01, climbing 1 per day; the last is in 2026.
    bars = daily([100.0 + i for i in range(300)], datetime(2025, 9, 1, tzinfo=MARKET_TZ))
    stats = price_stats(bars)
    last = 399.0
    assert stats["change_1d"] == pytest.approx((last / 398 - 1) * 100)
    assert stats["change_1w"] == pytest.approx((last / 394 - 1) * 100)
    assert stats["change_1y"] == pytest.approx((last / 147 - 1) * 100)
    dec31 = 100.0 + (datetime(2025, 12, 31) - datetime(2025, 9, 1)).days
    assert stats["change_ytd"] == pytest.approx((last / dec31 - 1) * 100)
    assert stats["high_52w"] == 400.0  # high = close + 1 on the last bar
    assert stats["low_52w"] == 147.0  # low over the last 252 bars
    assert stats["from_high"] == pytest.approx((399 / 400 - 1) * 100)
    assert stats["avg_volume"] == 1000


def test_price_stats_with_short_history() -> None:
    stats = price_stats(daily([10.0, 11.0], datetime(2026, 6, 1, tzinfo=MARKET_TZ)))
    assert stats["change_1d"] == pytest.approx(10)
    assert stats["change_1m"] is None
    assert stats["change_ytd"] is None


class FakeScreenerData:
    name = "fake"

    def __init__(self) -> None:
        self.fail_bars = False
        self.fail_fundamentals = False
        self.missing: set[str] = set()
        self.cap = 1e12
        self.calls: list[bool] = []

    def get_daily_bars(
        self, symbols: list[str], period: str, *, dividend_adjusted: bool = True
    ) -> dict[str, list[Bar]]:
        self.calls.append(dividend_adjusted)
        if self.fail_bars:
            raise ProviderError("down")
        # 30 daily bars ending Friday Jun 12, 2026: the last session closed
        # before the test clock (Monday Jun 15 at noon ET).
        start = datetime(2026, 5, 14, tzinfo=MARKET_TZ)
        return {s: daily([100.0 + i for i in range(30)], start) for s in symbols}

    def get_fundamentals(self, symbols: list[str]) -> dict[str, dict[str, float | None]]:
        if self.fail_fundamentals:
            raise ProviderError("down")
        return {
            s: {
                "market_cap": self.cap * (i + 1),
                "pe_ratio": 10.0 * (i + 1),
                "forward_pe": None,
                "dividend_yield": 1.0 if s == "MSFT" else None,
                "beta": 1.0,
                "avg_volume": None,
            }
            for i, s in enumerate(symbols)
            if s not in self.missing
        }


class Harness:
    def __init__(self) -> None:
        self.factory: sessionmaker[Session] = memory_sessions()
        self.data = FakeScreenerData()
        self.tasks: list[Callable[[], None]] = []
        self.now = FIXED_NOW
        self.service = ScreenerService(
            [self.data],
            directory(),
            self.factory,
            clock=lambda: self.now,
            run_in_background=self.tasks.append,
        )

    def rows(self) -> dict[str, ScreenerRow]:
        with self.factory() as db:
            return {r.symbol: r for r in db.scalars(select(ScreenerRow)).all()}


@pytest.fixture
def h() -> Harness:
    return Harness()


def test_build_creates_one_row_per_stock(h: Harness) -> None:
    assert h.service.build() == 5  # the fake directory has 5 stocks and 1 ETF
    rows = h.rows()
    assert "SPY" not in rows
    aapl = rows["AAPL"]
    assert aapl.sector == "Information Technology"
    assert aapl.price == 129.0
    assert aapl.market_cap == 1e12
    assert aapl.avg_volume == 1000  # filled from bars when fundamentals lack it
    assert aapl.as_of == FIXED_NOW


def test_failed_fundamentals_keep_yesterdays_values(h: Harness) -> None:
    h.service.build()
    h.data.cap = 5e12
    h.data.missing = {"AAPL"}
    h.service.build()
    rows = h.rows()
    assert rows["AAPL"].market_cap == 1e12  # kept from the previous build
    assert rows["AMZN"].market_cap == 5e12 * 2

    h.data.fail_fundamentals = True
    h.service.build()
    assert h.rows()["AMZN"].market_cap == 5e12 * 2


def test_build_without_prices_fails_and_keeps_old_rows(h: Harness) -> None:
    h.service.build()
    h.data.fail_bars = True
    with pytest.raises(ProviderError):
        h.service.build()
    assert len(h.rows()) == 5


def test_stocks_without_fresh_prices_keep_their_previous_row(h: Harness) -> None:
    # A rate-limited chunk must not make stocks vanish from the screener.
    h.service.build()
    original = h.data.get_daily_bars

    def partial(symbols: list[str], period: str, **kwargs: bool) -> dict[str, list[Bar]]:
        bars = original(symbols, period, **kwargs)
        bars.pop("AAPL")
        return bars

    h.data.get_daily_bars = partial  # type: ignore[method-assign]
    h.now = FIXED_NOW + timedelta(hours=1)  # same settled session (Friday)
    assert h.service.build() == 5
    rows = h.rows()
    assert rows["AAPL"].as_of == FIXED_NOW  # yesterday's row, kept as it was
    assert rows["MSFT"].as_of == FIXED_NOW + timedelta(hours=1)


def test_a_build_with_no_fresh_prices_at_all_changes_nothing(h: Harness) -> None:
    h.service.build()
    h.data.get_daily_bars = lambda symbols, period, **kw: {"ZZZZ": []}  # type: ignore[method-assign,assignment]
    with pytest.raises(ProviderError, match="no fresh prices"):
        h.service.build()
    assert len(h.rows()) == 5


def test_refresh_runs_one_build_at_a_time(h: Harness) -> None:
    assert h.service.refresh() is True
    assert h.service.refresh() is False  # already building
    with h.factory() as db:
        assert h.service.status(db).building is True
    h.tasks.pop()()
    with h.factory() as db:
        status = h.service.status(db)
    assert (status.building, status.count, status.last_error) == (False, 5, None)


def test_refresh_records_errors(h: Harness) -> None:
    h.data.fail_bars = True
    h.service.refresh()
    h.tasks.pop()()
    with h.factory() as db:
        assert "down" in (h.service.status(db).last_error or "")


def test_refresh_if_stale(h: Harness) -> None:
    assert h.service.refresh_if_stale() is True  # no data yet
    h.tasks.pop()()
    assert h.service.refresh_if_stale() is False  # fresh
    h.now = FIXED_NOW + timedelta(hours=21)
    assert h.service.refresh_if_stale() is True


def query(h: Harness, **kw: object) -> list[str]:
    with h.factory() as db:
        return [r.symbol for r in h.service.query(db, ScreenerQuery(**kw)).rows]  # type: ignore[arg-type]


def test_query_filters_and_sorts(h: Harness) -> None:
    h.service.build()
    assert query(h) == ["MSFT", "BRK.B", "A", "AMZN", "AAPL"]  # market cap, largest first
    assert query(h, sort="symbol", descending=False)[:2] == ["A", "AAPL"]
    assert query(h, sectors=["Information Technology"]) == ["MSFT", "AAPL"]
    assert query(h, ranges={"pe_ratio": Range(min=20, max=40)}) == ["BRK.B", "A", "AMZN"]
    assert query(h, ranges={"dividend_yield": Range(min=0.5)}) == ["MSFT"]  # None never matches


def test_query_puts_missing_values_last_and_pages(h: Harness) -> None:
    h.service.build()
    assert query(h, sort="dividend_yield", descending=False)[0] == "MSFT"
    with h.factory() as db:
        page = h.service.query(db, ScreenerQuery(limit=2, offset=2))
    assert page.total == 5
    assert [r.symbol for r in page.rows] == ["A", "AMZN"]
    assert page.as_of == FIXED_NOW


def test_sectors_and_saved_screens(h: Harness) -> None:
    h.service.build()
    with h.factory() as db:
        assert "Financials" in h.service.sectors(db)
        saved = h.service.save(
            db,
            SavedScreenIn(
                name=" Cheap tech ",
                filters=ScreenerFilters(
                    sectors=["Information Technology"], ranges={"pe_ratio": Range(max=25)}
                ),
            ),
        )
        assert saved.name == "Cheap tech"
        listed = h.service.saved(db)
        assert listed[0].filters.ranges["pe_ratio"].max == 25
        h.service.delete_saved(db, saved.id)
        assert h.service.saved(db) == []
        with pytest.raises(NotFound):
            h.service.delete_saved(db, 999)


# ---------------------------------------------------------------- review of PR #10
def test_unfinished_bars_are_never_published(h: Harness) -> None:
    # Regression: a refresh during trading stored today's unfinished bar as the close.
    original = h.data.get_daily_bars

    def with_today(symbols: list[str], period: str, **kwargs: bool) -> dict[str, list[Bar]]:
        bars = original(symbols, period, **kwargs)
        today = datetime(2026, 6, 15, tzinfo=MARKET_TZ)  # Monday, market open at noon
        for sym in bars:
            bars[sym] = bars[sym] + daily([999.0], today)
        return bars

    h.data.get_daily_bars = with_today  # type: ignore[method-assign]
    h.service.build()
    assert h.rows()["AAPL"].price == 129.0  # Friday's close, not today's $999


def test_stocks_missing_the_last_session_count_as_stale(h: Harness) -> None:
    h.service.build()
    original = h.data.get_daily_bars

    def one_day_old(symbols: list[str], period: str, **kwargs: bool) -> dict[str, list[Bar]]:
        bars = original(symbols, period, **kwargs)
        bars["AAPL"] = bars["AAPL"][:-1]  # its Friday bar is missing
        return bars

    h.data.get_daily_bars = one_day_old  # type: ignore[method-assign]
    h.now = FIXED_NOW + timedelta(hours=1)
    h.service.build()
    assert h.rows()["AAPL"].as_of == FIXED_NOW  # kept yesterday's row
    assert h.rows()["MSFT"].as_of == FIXED_NOW + timedelta(hours=1)


def test_screener_uses_closes_without_dividend_adjustment(h: Harness) -> None:
    # Regression: dividend-adjusted closes turned price returns into total returns.
    h.service.build()
    assert h.data.calls == [False]


def test_a_failed_build_is_retried_hourly_even_with_fresh_data(h: Harness) -> None:
    # Regression: a failed 5:15 PM build waited until the afternoon data was 20 h old.
    h.service.refresh()
    h.tasks.pop()()  # a good build
    h.data.fail_bars = True
    h.service.refresh()
    h.tasks.pop()()  # the nightly build fails
    h.data.fail_bars = False
    assert h.service.refresh_if_stale() is True
    h.tasks.pop()()
    with h.factory() as db:
        assert h.service.status(db).last_error is None


# ---------------------------------------------------------------- review of PR #12
def test_build_status_is_shared_between_processes(h: Harness) -> None:
    # Regression: the worker's build was invisible to the API, whose Refresh
    # button then started a second full download.
    worker = ScreenerService(
        [h.data], directory(), h.factory, clock=lambda: h.now, run_in_background=h.tasks.append
    )
    api = h.service  # same database, different service instance (another process)
    assert worker.refresh() is True
    assert api.refresh() is False  # sees the worker's claim
    with h.factory() as db:
        assert api.status(db).building is True
    h.tasks.pop()()  # the worker's build finishes
    with h.factory() as db:
        assert api.status(db).building is False
    assert api.refresh() is True


def test_build_errors_are_visible_to_every_process(h: Harness) -> None:
    worker = ScreenerService(
        [h.data], directory(), h.factory, clock=lambda: h.now, run_in_background=h.tasks.append
    )
    h.data.fail_bars = True
    worker.refresh()
    h.tasks.pop()()
    with h.factory() as db:
        assert "down" in (h.service.status(db).last_error or "")


def test_a_crashed_build_does_not_block_forever(h: Harness) -> None:
    assert h.service.refresh() is True
    h.tasks.clear()  # the process died mid-build: never finishes
    assert h.service.refresh() is False
    h.now = FIXED_NOW + timedelta(minutes=31)
    with h.factory() as db:
        assert h.service.status(db).building is False
    assert h.service.refresh() is True


def test_a_build_that_lost_its_claim_cannot_overwrite_the_newer_one(h: Harness) -> None:
    # Regression: a stalled build kept running after its claim expired, then
    # replaced the newer build's rows and cleared its "running" flag.
    assert h.service.refresh() is True
    stalled = h.tasks.pop()
    h.now = FIXED_NOW + timedelta(minutes=31)
    assert h.service.refresh() is True  # takes over the stale claim
    replacement = h.tasks.pop()

    h.data.cap = 5e12  # the replacement sees newer fundamentals
    with h.factory() as db:
        assert h.service.status(db).building is True
    replacement()
    assert h.rows()["AAPL"].market_cap == 5e12

    h.data.cap = 1e12
    h.service.refresh()  # nothing running now: a third build claims...
    third = h.tasks.pop()
    stalled()  # ...and the first one finally finishes: discarded
    assert h.rows()["AAPL"].market_cap == 5e12
    with h.factory() as db:
        status = h.service.status(db)
        assert status.building is True  # the third build's claim is untouched
        assert status.last_error is None
    third()
    with h.factory() as db:
        assert h.service.status(db).building is False


def test_a_build_without_a_claim_still_works_directly(h: Harness) -> None:
    assert h.service.build() == len(h.rows())
