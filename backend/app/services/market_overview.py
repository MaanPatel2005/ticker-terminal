"""Market overview: indices, sector performance, market hours, and an S&P 500
snapshot (movers, breadth, heat map) built from one batch download."""

import logging
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from app.core.cache import Cache, TTLCache
from app.core.refresh import BackgroundRefresh
from app.providers.base import BatchBarsProvider, ProviderError
from app.schemas.market import Bar, Quote
from app.schemas.overview import (
    Breadth,
    MarketSnapshot,
    MarketStatus,
    SectorPerformance,
    StockMove,
)
from app.services.fallback import first_success
from app.services.market_hours import market_status
from app.services.ranges import market_date
from app.services.symbols import SymbolDirectory

logger = logging.getLogger(__name__)

INDICES: dict[str, str] = {
    "^GSPC": "S&P 500",
    "^IXIC": "Nasdaq Composite",
    "^DJI": "Dow Jones Industrial Average",
    "^RUT": "Russell 2000",
    "^VIX": "Cboe Volatility Index (VIX)",
}

SECTORS: dict[str, str] = {
    "XLK": "Technology",
    "XLF": "Financials",
    "XLV": "Health care",
    "XLY": "Consumer discretionary",
    "XLP": "Consumer staples",
    "XLE": "Energy",
    "XLI": "Industrials",
    "XLB": "Materials",
    "XLU": "Utilities",
    "XLRE": "Real estate",
    "XLC": "Communication services",
}

# Trading days back for each return period.
LOOKBACK = {"1D": 1, "1W": 5, "1M": 21}
TOP_N = 10


def pct(now: float, then: float) -> float:
    return (now / then - 1) * 100


def period_returns(bars: list[Bar]) -> dict[str, float | None]:
    """1D, 1W, 1M and YTD percent returns from daily bars (oldest first)."""
    closes = [b.close for b in bars]
    last = closes[-1]
    out: dict[str, float | None] = {
        key: pct(last, closes[-1 - n]) if len(closes) > n else None for key, n in LOOKBACK.items()
    }
    year = market_date(bars[-1].time).year
    prior = [b.close for b in bars if market_date(b.time).year < year]
    out["YTD"] = pct(last, prior[-1]) if prior else None
    return out


def build_snapshot(
    bars_by_symbol: dict[str, list[Bar]], symbols: SymbolDirectory, now: datetime
) -> MarketSnapshot:
    moves: list[StockMove] = []
    session = None
    for sym, bars in bars_by_symbol.items():
        info = symbols.get(sym)
        if info is None or len(bars) < 2 or bars[-2].close == 0:
            continue
        last, prev = bars[-1], bars[-2]
        session = max(session, market_date(last.time)) if session else market_date(last.time)
        moves.append(
            StockMove(
                symbol=info.symbol,
                name=info.name,
                sector=info.category,
                price=last.close,
                change_percent=pct(last.close, prev.close),
                volume=last.volume,
            )
        )
    if not moves or session is None:
        raise ProviderError("snapshot had no usable stocks")

    by_change = sorted(moves, key=lambda m: m.change_percent, reverse=True)
    return MarketSnapshot(
        as_of=now,
        session_date=session,
        breadth=Breadth(
            advancers=sum(m.change_percent > 0 for m in moves),
            decliners=sum(m.change_percent < 0 for m in moves),
            unchanged=sum(m.change_percent == 0 for m in moves),
        ),
        gainers=[m for m in by_change[:TOP_N] if m.change_percent > 0],
        losers=[m for m in reversed(by_change[-TOP_N:]) if m.change_percent < 0],
        most_active=sorted(moves, key=lambda m: m.volume, reverse=True)[:TOP_N],
        stocks=sorted(moves, key=lambda m: (m.sector, m.symbol)),
    )


class MarketOverviewService:
    def __init__(
        self,
        providers: Sequence[BatchBarsProvider],
        symbols: SymbolDirectory,
        cache: Cache | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        run_in_background: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self._providers = providers
        self._symbols = symbols
        self._cache = cache or TTLCache()
        self._clock = clock
        self._snapshot: BackgroundRefresh[MarketSnapshot] = (
            BackgroundRefresh(
                self._build_snapshot, self._snapshot_ttl, run_in_background=run_in_background
            )
            if run_in_background
            else BackgroundRefresh(self._build_snapshot, self._snapshot_ttl)
        )

    def status(self) -> MarketStatus:
        return market_status(self._clock())

    def indices(self) -> list[Quote]:
        def one(symbol: str) -> Quote | None:
            try:
                quote, _ = self._cache.get_or_fetch(
                    ("index", symbol),
                    60,
                    lambda: first_success(self._providers, lambda p: p.get_quote(symbol)),
                    fallback_on=(ProviderError,),
                )
            except ProviderError:
                return None
            return quote.model_copy(update={"name": INDICES[symbol]})

        with ThreadPoolExecutor(max_workers=len(INDICES)) as pool:
            results = list(pool.map(one, INDICES))
        quotes = [q for q in results if q is not None]
        if not quotes:
            raise ProviderError("no index quotes available")
        return quotes

    def sectors(self) -> list[SectorPerformance]:
        bars_by_symbol, _ = self._cache.get_or_fetch(
            ("sector-bars",),
            900,
            # Two years, so the prior year's last close (the YTD baseline) is always
            # included, even in late December.
            lambda: first_success(self._providers, lambda p: p.get_daily_bars(list(SECTORS), "2y")),
            fallback_on=(ProviderError,),
        )
        return [
            SectorPerformance(
                symbol=sym,
                name=name,
                price=bars_by_symbol[sym][-1].close,
                returns=period_returns(bars_by_symbol[sym]),
            )
            for sym, name in SECTORS.items()
            if bars_by_symbol.get(sym)
        ]

    def snapshot(self) -> MarketSnapshot:
        snapshot, refreshing = self._snapshot.get()
        return snapshot.model_copy(update={"refreshing": refreshing})

    def _snapshot_ttl(self) -> float:
        return 300 if self.status().state != "closed" else 1800

    def _build_snapshot(self) -> MarketSnapshot:
        stocks = [s.symbol for s in self._symbols.all() if s.type == "stock"]
        bars = first_success(self._providers, lambda p: p.get_daily_bars(stocks, "5d"))
        return build_snapshot(bars, self._symbols, self._clock())
