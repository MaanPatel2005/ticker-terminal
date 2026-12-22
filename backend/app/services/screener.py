"""The S&P 500 stock screener.

A nightly job (and a manual refresh) rebuilds one row per stock:
- prices and returns from one batch download of two years of daily bars
- fundamentals (market cap, P/E, dividend yield, beta, average volume) from one
  request per stock; stocks whose request fails keep yesterday's values

Queries then filter and sort that table with SQL, so screening is instant no
matter how slow the data sources are. The build runs in a background thread.
"""

import logging
import threading
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import asc, delete, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import JobStatus, SavedScreen, ScreenerRow
from app.providers.base import ProviderError, ScreenerDataProvider
from app.schemas.market import Bar
from app.schemas.screener import (
    SavedScreenIn,
    SavedScreenOut,
    ScreenerQuery,
    ScreenerResult,
    ScreenerRowOut,
    ScreenerStatus,
)
from app.services.fallback import first_success
from app.services.market_hours import last_closed_session
from app.services.ranges import market_date
from app.services.symbols import SymbolDirectory
from app.services.trading import NotFound

logger = logging.getLogger(__name__)


class Superseded(Exception):
    """This build's claim expired and another build took over."""


# Trading days back for each return period.
PERIODS = {"change_1d": 1, "change_1w": 5, "change_1m": 21, "change_3m": 63, "change_1y": 252}
YEAR = 252  # trading days in a year (52-week range)
QUARTER = 63  # trading days in three months (average volume fallback)
JOB = "screener"
# A build normally takes about a minute; a claim this old means it crashed.
STALE_CLAIM = timedelta(minutes=30)
FUNDAMENTAL_FIELDS = (
    "market_cap",
    "pe_ratio",
    "forward_pe",
    "dividend_yield",
    "beta",
    "avg_volume",
)


def pct(now: float, then: float) -> float | None:
    return (now / then - 1) * 100 if then else None


def price_stats(bars: list[Bar]) -> dict[str, float | None]:
    """Returns, 52-week range, and distance from the high, from daily bars (oldest first)."""
    closes = [b.close for b in bars]
    last = closes[-1]
    stats: dict[str, float | None] = {
        field: pct(last, closes[-1 - n]) if len(closes) > n else None
        for field, n in PERIODS.items()
    }
    year = market_date(bars[-1].time).year
    prior = [b.close for b in bars if market_date(b.time).year < year]
    stats["change_ytd"] = pct(last, prior[-1]) if prior else None
    window = bars[-YEAR:]
    high = max(b.high for b in window)
    stats["high_52w"] = high
    stats["low_52w"] = min(b.low for b in window)
    stats["from_high"] = pct(last, high)
    volumes = [b.volume for b in bars[-QUARTER:] if b.volume]
    stats["avg_volume"] = sum(volumes) / len(volumes) if volumes else None
    return stats


class ScreenerService:
    def __init__(
        self,
        providers: Sequence[ScreenerDataProvider],
        symbols: SymbolDirectory,
        session_factory: Callable[[], Session] | sessionmaker[Session],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        run_in_background: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self._providers = providers
        self._symbols = symbols
        self._sessions = session_factory
        self._clock = clock
        self._run = run_in_background or (
            lambda task: threading.Thread(target=task, daemon=True).start()
        )
        self._state_lock = threading.Lock()
        self._building = False
        self._last_error: str | None = None

    # ---- building -----------------------------------------------------
    def refresh(self) -> bool:
        """Start a rebuild in the background. Returns False if one is already running
        (in this process or another: the claim lives in the database)."""
        token = self._claim()
        if token is None:
            return False
        self._run(lambda: self._build_safely(token))
        return True

    def refresh_if_stale(self, max_age_hours: float = 20) -> bool:
        """Rebuild if the last build failed, or the data is missing or older than
        `max_age_hours`. Runs hourly, so a failed build is retried within the hour."""
        with self._sessions() as db:
            job = db.get(JobStatus, JOB)
            failed = job is not None and job.last_error is not None
            as_of = db.scalar(select(func.max(ScreenerRow.as_of)))
        if failed:
            return self.refresh()
        if as_of is not None and (self._clock() - as_of).total_seconds() < max_age_hours * 3600:
            return False
        return self.refresh()

    def _claim(self) -> str | None:
        """Mark the build as running, unless another one is (a claim older than
        STALE_CLAIM is treated as a crashed build and can be taken over).
        Returns this build's token, or None if another build holds the claim."""
        now = self._clock()
        token = uuid.uuid4().hex
        with self._sessions() as db:
            if db.get(JobStatus, JOB) is None:
                db.add(JobStatus(name=JOB, running=False))
                try:
                    db.commit()
                except IntegrityError:
                    db.rollback()  # another process created it first
            claimed = db.execute(
                update(JobStatus)
                .where(
                    JobStatus.name == JOB,
                    or_(JobStatus.running.is_(False), JobStatus.started_at < now - STALE_CLAIM),
                )
                .values(running=True, started_at=now, token=token)
            )
            db.commit()
            return token if getattr(claimed, "rowcount", 0) == 1 else None

    def _finish(self, token: str, error: str | None) -> None:
        """Record the outcome, but only while this build still holds the claim."""
        with self._sessions() as db:
            db.execute(
                update(JobStatus)
                .where(JobStatus.name == JOB, JobStatus.token == token)
                .values(running=False, finished_at=self._clock(), last_error=error)
            )
            db.commit()

    def _build_safely(self, token: str) -> None:
        try:
            count = self.build(token)
            logger.info("Screener rebuilt: %d stocks", count)
            self._finish(token, None)
        except Superseded:
            logger.warning("Screener build ran past its claim and was replaced; discarded")
        except Exception as exc:
            logger.exception("Screener build failed")
            self._finish(token, (str(exc) or type(exc).__name__)[:300])

    def build(self, token: str | None = None) -> int:
        """Download data and replace the screener table. Returns the number of rows.

        With a claim token, the rows are only published if the claim is still
        ours, checked inside the same transaction that replaces them."""
        stocks = [s for s in self._symbols.all() if s.type == "stock"]
        tickers = [s.symbol for s in stocks]
        # The screener shows prices from the last close. During trading hours
        # Yahoo also returns today's unfinished bar, so cut bars off at the last
        # settled session, and treat a stock missing that session as stale.
        settled = last_closed_session(self._clock())
        if settled is None:
            raise ProviderError("no closed trading session yet")
        session_day = market_date(settled.open)
        raw = first_success(
            self._providers,
            # Split-adjusted but not dividend-adjusted: returns are price returns.
            lambda p: p.get_daily_bars(tickers, "2y", dividend_adjusted=False),
        )
        bars: dict[str, list[Bar]] = {}
        for sym, downloaded in raw.items():
            settled_bars = [b for b in downloaded if market_date(b.time) <= session_day]
            if settled_bars and market_date(settled_bars[-1].time) == session_day:
                bars[sym] = settled_bars
        try:
            fundamentals = first_success(self._providers, lambda p: p.get_fundamentals(tickers))
        except ProviderError:
            fundamentals = {}  # keep yesterday's fundamentals for everyone
        now = self._clock()

        with self._sessions() as db:
            previous = {r.symbol: r for r in db.scalars(select(ScreenerRow)).all()}
            rows: list[ScreenerRow] = []
            kept: list[str] = []
            for info in stocks:
                symbol_bars = bars.get(info.symbol)
                if not symbol_bars:
                    # No fresh prices (e.g. rate-limited even after the retry):
                    # keep yesterday's row rather than dropping the stock.
                    old = previous.get(info.symbol)
                    if old is not None:
                        db.expunge(old)
                        rows.append(old)
                        kept.append(info.symbol)
                    continue
                stats = price_stats(symbol_bars)
                found = fundamentals.get(info.symbol)
                old = previous.get(info.symbol)
                values: dict[str, float | None] = {}
                for field in FUNDAMENTAL_FIELDS:
                    if found is not None:
                        values[field] = found.get(field)
                    else:
                        values[field] = getattr(old, field) if old else None
                if values["avg_volume"] is None:
                    values["avg_volume"] = stats["avg_volume"]
                rows.append(
                    ScreenerRow(
                        symbol=info.symbol,
                        name=info.name,
                        sector=info.category,
                        price=symbol_bars[-1].close,
                        as_of=now,
                        **{k: v for k, v in stats.items() if k != "avg_volume"},
                        **values,
                    )
                )
            if not rows or len(kept) == len(rows):
                raise ProviderError("screener build got no fresh prices")
            if kept:
                logger.warning("Kept previous screener data for %d stocks", len(kept))
            if token is not None:
                # A write on the claim row first: it locks the row (Postgres) or the
                # database (SQLite) until commit, so no other build can take over
                # between this check and the replacement below.
                fenced = db.execute(
                    update(JobStatus)
                    .where(JobStatus.name == JOB, JobStatus.token == token)
                    .values(token=token)
                )
                if getattr(fenced, "rowcount", 0) != 1:
                    db.rollback()
                    raise Superseded()
            # Replace the table in one transaction: readers see old or new, never half.
            db.execute(delete(ScreenerRow))
            db.add_all([self._copy(r) for r in rows])
            db.commit()
            return len(rows)

    @staticmethod
    def _copy(row: ScreenerRow) -> ScreenerRow:
        """A fresh, unattached row with the same values (safe to insert after the delete)."""
        columns = ScreenerRow.__table__.columns.keys()
        return ScreenerRow(**{c: getattr(row, c) for c in columns})

    def status(self, db: Session) -> ScreenerStatus:
        as_of, count = db.execute(select(func.max(ScreenerRow.as_of), func.count())).one()
        job = db.get(JobStatus, JOB)
        building = bool(
            job
            and job.running
            and job.started_at is not None
            and self._clock() - job.started_at < STALE_CLAIM
        )
        return ScreenerStatus(
            as_of=as_of,
            count=count,
            building=building,
            last_error=job.last_error if job else None,
        )

    # ---- querying -----------------------------------------------------
    def query(self, db: Session, q: ScreenerQuery) -> ScreenerResult:
        conditions = []
        if q.sectors:
            conditions.append(ScreenerRow.sector.in_(q.sectors))
        for field, bounds in q.ranges.items():
            column = getattr(ScreenerRow, field)
            if bounds.min is not None:
                conditions.append(column >= bounds.min)
            if bounds.max is not None:
                conditions.append(column <= bounds.max)

        total = db.scalar(select(func.count()).select_from(ScreenerRow).where(*conditions)) or 0
        sort_column = getattr(ScreenerRow, q.sort)
        order = desc(sort_column) if q.descending else asc(sort_column)
        rows = db.scalars(
            select(ScreenerRow)
            .where(*conditions)
            # Missing values sort last either way; symbol breaks ties.
            .order_by(sort_column.is_(None), order, ScreenerRow.symbol)
            .limit(q.limit)
            .offset(q.offset)
        ).all()
        as_of = db.scalar(select(func.max(ScreenerRow.as_of)))
        return ScreenerResult(
            as_of=as_of, total=total, rows=[ScreenerRowOut.model_validate(r) for r in rows]
        )

    def sectors(self, db: Session) -> list[str]:
        return list(db.scalars(select(ScreenerRow.sector).distinct().order_by(ScreenerRow.sector)))

    # ---- saved screens ------------------------------------------------
    @staticmethod
    def saved(db: Session) -> list[SavedScreenOut]:
        screens = db.scalars(select(SavedScreen).order_by(SavedScreen.id)).all()
        return [SavedScreenOut.model_validate(s) for s in screens]

    @staticmethod
    def save(db: Session, body: SavedScreenIn) -> SavedScreenOut:
        screen = SavedScreen(name=body.name.strip(), filters=body.filters.model_dump())
        db.add(screen)
        db.commit()
        return SavedScreenOut.model_validate(screen)

    @staticmethod
    def delete_saved(db: Session, screen_id: int) -> None:
        screen = db.get(SavedScreen, screen_id)
        if screen is None:
            raise NotFound(f"saved screen {screen_id} not found")
        db.delete(screen)
        db.commit()
