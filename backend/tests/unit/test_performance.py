from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import EquitySnapshot
from app.services.performance import PerformanceService
from app.services.ranges import MARKET_TZ
from tests.fakes import FIXED_NOW, MARKET_OPEN, make_bars
from tests.unit.test_order_types import place
from tests.unit.test_trading import Env

D = Decimal
MONDAY_CLOSE = FIXED_NOW.replace(hour=20, minute=0)  # 4:00 PM ET


@pytest.fixture
def env() -> Env:
    e = Env()
    # The account started on Wednesday Jun 10, before the market opened.
    account = e.trading.account(e.db)
    account.created_at = MARKET_OPEN - timedelta(days=5, hours=4)
    e.db.commit()
    # SPY daily closes: $400 on Jun 9 (the close before the start), then up.
    start = int(MARKET_OPEN.replace(hour=4).timestamp()) - 6 * 86400  # Jun 9, midnight ET
    e.provider.bars = make_bars([400.0, 404.0, 408.0], start)
    return e


def perf(env: Env) -> PerformanceService:
    return PerformanceService(env.trading, env.market, clock=env.clock)


def test_snapshot_waits_until_after_the_close(env: Env) -> None:
    env.provider.as_of = MONDAY_CLOSE  # quotes carry the closing print
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=10)  # inside the 15-min quote delay
    assert perf(env).record_snapshot(env.db) is None
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=21)
    snap = perf(env).record_snapshot(env.db)
    assert snap is not None
    assert snap.date.isoformat() == "2026-06-15"
    assert snap.equity == D("100000.00")
    assert snap.benchmark_close == D("100.0000")  # FakeProvider quotes every symbol at $100
    assert perf(env).record_snapshot(env.db) is None  # once per day


def test_no_snapshot_for_a_close_before_the_account_started(env: Env) -> None:
    account = env.trading.account(env.db)
    account.created_at = MONDAY_CLOSE + timedelta(hours=1)
    env.db.commit()
    env.clock.now = MONDAY_CLOSE + timedelta(hours=2)
    assert perf(env).record_snapshot(env.db) is None


def test_reset_removes_snapshots(env: Env) -> None:
    env.provider.as_of = MONDAY_CLOSE
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=30)
    perf(env).record_snapshot(env.db)
    env.trading.reset(env.db, D("50000"))
    assert env.db.scalars(select(EquitySnapshot)).all() == []


def test_performance_compares_the_account_with_spy(env: Env) -> None:
    # A saved snapshot for Friday Jun 12: account up 2%, SPY at $408 (+2% from $400).
    env.db.add(
        EquitySnapshot(
            date=MARKET_OPEN.date() - timedelta(days=3),
            equity=D("102000"),
            cash=D("102000"),
            positions_value=D("0"),
            benchmark_close=D("408"),
            recorded_at=FIXED_NOW,
        )
    )
    env.db.commit()
    env.provider.price = 100.0  # live SPY quote: $100, so SPY looks down 75% today

    result = perf(env).performance(env.db)

    dates = [p.date.isoformat() for p in result.points]
    assert dates == ["2026-06-10", "2026-06-12", "2026-06-15"]
    start, friday, today = result.points
    assert (start.account_return, start.benchmark_return) == (D("0.00"), D("0.00"))
    assert (friday.account_return, friday.benchmark_return) == (D("2.00"), D("2.00"))
    assert today.equity == D("100000.00")
    assert result.account_return == D("0.00")
    assert result.benchmark_return == D("-75.00")
    assert result.benchmark == "SPY"


def test_performance_on_the_first_day_has_one_live_point(env: Env) -> None:
    account = env.trading.account(env.db)
    account.created_at = MARKET_OPEN - timedelta(hours=1)
    env.db.commit()
    place(env, "buy", 10)
    points = perf(env).performance(env.db).points
    assert len(points) == 1
    assert points[0].account_return == D("0.00")  # bought at $100, still $100; minus $1 fee ~0


def test_performance_without_benchmark_data(env: Env) -> None:
    env.provider.bars = []
    result = perf(env).performance(env.db)
    assert result.benchmark_return is None
    assert result.account_return == D("0.00")


# ---------------------------------------------------------------- review of PR #9
def test_a_missed_close_is_skipped_once_the_next_session_starts(env: Env) -> None:
    # Regression: Monday's snapshot was saved on Tuesday with Tuesday's trades and prices.
    env.provider.as_of = MONDAY_CLOSE
    tuesday_open = MONDAY_CLOSE + timedelta(hours=17, minutes=30)
    env.clock.now = tuesday_open + timedelta(hours=1)
    assert perf(env).record_snapshot(env.db) is None
    env.clock.now = MONDAY_CLOSE + timedelta(hours=12)  # overnight is still fine
    assert perf(env).record_snapshot(env.db) is not None


def test_no_snapshot_until_every_closing_price_is_final(env: Env) -> None:
    # Regression: a 3:55 PM quote was saved as the close and never corrected.
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=25)
    env.provider.as_of = MONDAY_CLOSE - timedelta(minutes=5)  # not the closing print yet
    assert perf(env).record_snapshot(env.db) is None
    env.provider.trade_time_known = False
    env.provider.as_of = MONDAY_CLOSE
    assert perf(env).record_snapshot(env.db) is None  # no trade time: can't confirm
    env.provider.trade_time_known = True
    assert perf(env).record_snapshot(env.db) is not None  # retried and saved


def test_holdings_are_valued_at_their_closing_prices(env: Env) -> None:
    env.clock.now = MARKET_OPEN
    place(env, "buy", 10)  # $100 each, $1 commission
    env.provider.as_of = MONDAY_CLOSE
    env.provider.price = 105.0
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=30)
    snap = perf(env).record_snapshot(env.db)
    assert snap is not None
    assert snap.positions_value == D("1050.00")
    assert snap.equity == D("100049.00")  # 98,999 cash + 1,050


def test_a_reset_during_a_snapshot_wins(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: a snapshot computed before a reset was saved after it.
    env.provider.as_of = MONDAY_CLOSE
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=30)
    service = perf(env)
    original = service._closing_prices

    def reset_while_fetching(symbols, close):  # type: ignore[no-untyped-def]
        prices = original(symbols, close)
        env.trading.reset(env.db, D("50000"))  # Settings page reset mid-snapshot
        return prices

    monkeypatch.setattr(service, "_closing_prices", reset_while_fetching)
    assert service.record_snapshot(env.db) is None
    assert env.db.scalars(select(EquitySnapshot)).all() == []


def test_a_fill_at_the_open_during_a_snapshot_cancels_it(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regression: a snapshot that started before the open saved cash after a fill.
    env.provider.as_of = MONDAY_CLOSE
    env.clock.now = MONDAY_CLOSE + timedelta(hours=17, minutes=25)  # Tue 9:25 AM ET
    service = perf(env)
    original = service._closing_prices

    def open_and_fill(symbols, close):  # type: ignore[no-untyped-def]
        prices = original(symbols, close)
        env.clock.now = MONDAY_CLOSE + timedelta(hours=17, minutes=31)  # 9:31: market open
        env.provider.as_of = env.clock.now
        place(env, "buy", 10)  # fills immediately
        return prices

    monkeypatch.setattr(service, "_closing_prices", open_and_fill)
    assert service.record_snapshot(env.db) is None
    assert env.db.scalars(select(EquitySnapshot)).all() == []


def test_an_evening_reset_does_not_reuse_a_midday_spy_bar(env: Env) -> None:
    # Regression: SPY bars cached at noon (with an unfinished bar) were reused after the close.
    account = env.trading.account(env.db)
    today = MARKET_OPEN.astimezone(MARKET_TZ).replace(hour=0, minute=0)
    env.provider.bars = make_bars([400.0], int(today.timestamp()) - 86400 * 3) + make_bars(
        [410.0],
        int(today.timestamp()),  # Monday's bar, still trading at noon
    )
    perf(env)._benchmark_base(account.created_at)  # a midday Portfolio visit fills the cache

    env.provider.bars = env.provider.bars[:-1] + make_bars([415.0], int(today.timestamp()))
    env.clock.now = MONDAY_CLOSE + timedelta(hours=2)  # reset at 6 PM
    evening_start = MONDAY_CLOSE + timedelta(hours=2)
    assert perf(env)._benchmark_base(evening_start) == D("415.0000")  # the real close


def test_benchmark_ignores_the_session_in_progress(env: Env) -> None:
    today = MARKET_OPEN.astimezone(MARKET_TZ).replace(hour=0, minute=0)
    env.provider.bars = make_bars([400.0], int(today.timestamp()) - 86400 * 3) + make_bars(
        [999.0], int(today.timestamp())
    )
    assert perf(env)._benchmark_base(MARKET_OPEN) == D("400.0000")


def test_old_accounts_still_use_a_daily_baseline(env: Env) -> None:
    # Regression: after 330 days the baseline came from weekly bars.
    account = env.trading.account(env.db)
    account.created_at = MARKET_OPEN - timedelta(days=5, hours=4)
    env.db.commit()
    env.clock.now = MARKET_OPEN + timedelta(days=400)
    calls: list[object] = []
    original = env.provider.get_history

    def spy_history(symbol, interval, **kwargs):  # type: ignore[no-untyped-def]
        calls.append((interval, kwargs.get("start")))
        return original(symbol, interval, **kwargs)

    env.provider.get_history = spy_history  # type: ignore[method-assign]
    assert perf(env)._benchmark_base(account.created_at) == D("400.0000")
    assert calls[0][0] == "1d"


def test_benchmark_base_uses_the_close_before_the_start(env: Env) -> None:
    base = perf(env)._benchmark_base(env.trading.account(env.db).created_at)
    assert base == D("400.0000")
    # Started after Jun 10's close: that close ($404) is the base.
    later = MARKET_OPEN.astimezone(MARKET_TZ).replace(day=10, hour=17)
    assert perf(env)._benchmark_base(later) == D("404.0000")
