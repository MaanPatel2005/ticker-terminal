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
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=2)
    assert perf(env).record_snapshot(env.db) is None
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=6)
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
    env.clock.now = MONDAY_CLOSE + timedelta(minutes=10)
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


def test_benchmark_base_uses_the_close_before_the_start(env: Env) -> None:
    base = perf(env)._benchmark_base(env.trading.account(env.db).created_at)
    assert base == D("400.0000")
    # Started after Jun 10's close: that close ($404) is the base.
    later = MARKET_OPEN.astimezone(MARKET_TZ).replace(day=10, hour=17)
    assert perf(env)._benchmark_base(later) == D("404.0000")
