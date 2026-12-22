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

from app.db.models import EquitySnapshot, Position
from app.providers.base import ProviderError
from app.schemas.trading import PerformanceOut, PerformancePoint
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.market_hours import last_closed_session, order_session
from app.services.ranges import MARKET_TZ, market_date
from app.services.trading import TradingService, money, to_decimal

BENCHMARK = "SPY"
# Free quotes lag the market by up to ~15 minutes, so wait past that.
SNAPSHOT_DELAY = timedelta(minutes=20)
# A closing print is stamped at the close; allow a minute for the last trade.
CLOSE_TOLERANCE = timedelta(minutes=1)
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
        """Save the account's value at the last close, once. Safe to call often.

        Only saves when it can be right:
        - between the close (+ the quote delay) and the next open, since after
          the next open the account and prices no longer reflect that close;
        - with a closing price for every holding and for SPY (a quote whose
          trade time is the close), otherwise it waits for the next run;
        - under the trading lock, and only if the account was not reset meanwhile.
        """
        now = self._clock()
        session = last_closed_session(now)
        if session is None or now < session.close + SNAPSHOT_DELAY:
            return None
        upcoming = order_session(now)
        if upcoming is not None and upcoming.open <= now:
            return None  # the next session has started: too late to know that close
        day = market_date(session.open)
        if self._snapshot_exists(db, day):
            return None
        account = self._trading.account(db)
        start = self._start(account)
        if start >= session.close:
            return None  # the account did not exist (or was reset) after that close

        held = [p.symbol for p in db.scalars(select(Position)).all()]
        closes = self._closing_prices([*held, BENCHMARK], session.close)
        if closes is None:
            return None  # some closing price is not available yet

        with self._trading.lock:
            # Fetching prices takes time. If the next session opened meanwhile, a
            # fill may already have changed cash and shares: too late to save.
            now = self._clock()
            upcoming = order_session(now)
            if last_closed_session(now) != session or (
                upcoming is not None and upcoming.open <= now
            ):
                return None
            db.expire_all()  # see resets and fills made while prices were fetched
            account = self._trading.account(db)
            if self._start(account) != start or self._snapshot_exists(db, day):
                return None
            positions = db.scalars(select(Position)).all()
            if any(p.symbol not in closes for p in positions):
                return None
            positions_value = sum((closes[p.symbol] * p.quantity for p in positions), Decimal(0))
            snapshot = EquitySnapshot(
                date=day,
                equity=money(account.cash + positions_value),
                cash=money(account.cash),
                positions_value=money(positions_value),
                benchmark_close=closes[BENCHMARK],
                recorded_at=now,
            )
            db.add(snapshot)
            db.commit()
            return snapshot

    @staticmethod
    def _snapshot_exists(db: Session, day: date) -> bool:
        return db.scalar(select(EquitySnapshot.id).where(EquitySnapshot.date == day)) is not None

    def _closing_prices(self, symbols: list[str], close: datetime) -> dict[str, Decimal] | None:
        """Closing price for each symbol, or None unless every one is confirmed final."""
        wanted = list(dict.fromkeys(symbols))
        quotes = {q.symbol: q for q in self._market.quotes(wanted)}
        prices: dict[str, Decimal] = {}
        for symbol in wanted:
            quote = quotes.get(symbol)
            if (
                quote is None
                or quote.stale
                or quote.traded_at is None
                or quote.traded_at < close - CLOSE_TOLERANCE
            ):
                return None
            prices[symbol] = to_decimal(quote.price)
        return prices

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
        """SPY's last close at or before `start`: the price you could have bought it at.

        Always uses daily bars from a short window before the start, however old
        the account is (weekly bars cannot say when their close happened).
        """
        window_start = market_date(start) - timedelta(days=10)
        # Only settled closes: a bar for a session still in progress is not a close.
        settled = last_closed_session(self._clock())
        if settled is None:
            return None
        through = market_date(settled.open)
        try:
            bars = self._market.daily_bars(BENCHMARK, window_start, through)
        except (ProviderError, SymbolNotFound):
            return None
        closes = []
        for bar in bars:
            day = market_date(bar.time)
            closed_at = datetime.combine(day, REGULAR_CLOSE, tzinfo=MARKET_TZ)
            if closed_at <= start:
                closes.append(bar.close)
        if closes:
            return to_decimal(closes[-1])
        return to_decimal(bars[0].close) if bars else None
