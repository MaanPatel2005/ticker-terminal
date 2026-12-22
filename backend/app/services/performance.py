"""Account performance over time, compared with the S&P 500 (SPY).

A background job records the account's value a few minutes after every market
close (an "equity snapshot"). The chart is those snapshots plus a live point
for today, each turned into a percent return since the account started or was
last reset. SPY's return over the same period is the benchmark: the question
"would I have done better just buying the index?"
"""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import EquitySnapshot
from app.providers.base import ProviderError
from app.schemas.trading import PerformanceOut, PerformancePoint
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.market_hours import last_closed_session
from app.services.ranges import MARKET_TZ, market_date
from app.services.trading import TradingService, money, to_decimal

BENCHMARK = "SPY"
# Wait a little after the close so the final prices have settled.
SNAPSHOT_DELAY = timedelta(minutes=5)
REGULAR_CLOSE = time(16, 0)


def pct(now: Decimal, then: Decimal) -> Decimal:
    return money((now / then - 1) * 100)


class PerformanceService:
    def __init__(
        self,
        trading: TradingService,
        market: MarketDataService,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._trading = trading
        self._market = market
        self._clock = clock

    # ---- snapshots ----------------------------------------------------
    def record_snapshot(self, db: Session) -> EquitySnapshot | None:
        """Save the account's value for the last closed session, once. Safe to call often."""
        now = self._clock()
        session = last_closed_session(now)
        if session is None or now < session.close + SNAPSHOT_DELAY:
            return None
        account = self._trading.account(db)
        if self._start(account) >= session.close:
            return None  # the account did not exist (or was reset) after that close
        day = market_date(session.open)
        if db.scalar(select(EquitySnapshot).where(EquitySnapshot.date == day)) is not None:
            return None

        portfolio = self._trading.portfolio(db)
        snapshot = EquitySnapshot(
            date=day,
            equity=portfolio.equity,
            cash=portfolio.cash,
            positions_value=portfolio.positions_value,
            benchmark_close=self._benchmark_price(),
            recorded_at=now,
        )
        db.add(snapshot)
        db.commit()
        return snapshot

    # ---- performance --------------------------------------------------
    def performance(self, db: Session) -> PerformanceOut:
        account = self._trading.account(db)
        start = self._start(account)
        start_day = market_date(start)
        starting = account.starting_cash
        base = self._benchmark_base(start)

        def point(day: date, equity: Decimal, bench: Decimal | None) -> PerformancePoint:
            return PerformancePoint(
                date=day,
                equity=money(equity),
                account_return=pct(equity, starting),
                benchmark_return=pct(bench, base) if bench is not None and base else None,
            )

        by_day: dict[date, PerformancePoint] = {start_day: point(start_day, starting, base)}
        snapshots = db.scalars(
            select(EquitySnapshot)
            .where(EquitySnapshot.date >= start_day)
            .order_by(EquitySnapshot.date)
        ).all()
        for s in snapshots:
            by_day[s.date] = point(s.date, s.equity, s.benchmark_close)

        # Live point for today (replaces a same-day start or snapshot).
        today = market_date(self._clock())
        live = self._trading.portfolio(db)
        by_day[today] = point(today, live.equity, self._benchmark_price())

        points = [by_day[d] for d in sorted(by_day)]
        last = points[-1]
        return PerformanceOut(
            benchmark=BENCHMARK,
            start=start,
            starting_cash=starting,
            points=points,
            account_return=last.account_return,
            benchmark_return=last.benchmark_return,
        )

    # ---- internals ----------------------------------------------------
    @staticmethod
    def _start(account: object) -> datetime:
        reset_at = getattr(account, "reset_at", None)
        created_at: datetime = account.created_at  # type: ignore[attr-defined]
        return reset_at or created_at

    def _benchmark_price(self) -> Decimal | None:
        try:
            return to_decimal(self._market.quote(BENCHMARK).price)
        except (ProviderError, SymbolNotFound):
            return None

    def _benchmark_base(self, start: datetime) -> Decimal | None:
        """SPY's last close at or before `start`: the price you could have bought it at."""
        age = self._clock() - start
        range_ = "1Y" if age <= timedelta(days=330) else "5Y"
        try:
            history = self._market.history(BENCHMARK, range_, [])
        except (ProviderError, SymbolNotFound):
            return None
        closes = []
        for bar in history.bars:
            day = market_date(bar.time)
            closed_at = datetime.combine(day, REGULAR_CLOSE, tzinfo=MARKET_TZ)
            if closed_at <= start:
                closes.append(bar.close)
        if closes:
            return to_decimal(closes[-1])
        # Started before the history window: fall back to the oldest bar.
        return to_decimal(history.bars[0].close) if history.bars else None
