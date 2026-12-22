"""Market data use cases: quotes and price history with indicators.

Responsibilities:
- try providers in order (primary first, then fallbacks)
- cache results with a TTL that suits each kind of data
- attach indicator series to history
"""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime

import pandas as pd

from app.core.cache import Cache, TTLCache
from app.providers.base import MarketDataProvider, ProviderError
from app.schemas.market import Bar, History, Point, Quote
from app.services import indicators
from app.services.fallback import first_success
from app.services.ranges import RANGES, fetch_start, market_date, session_cutoff, visible_start
from app.services.symbols import SymbolDirectory

logger = logging.getLogger(__name__)

QUOTE_TTL = 30


class SymbolNotFound(Exception):
    """The symbol is not in the supported universe."""


class MarketDataService:
    def __init__(
        self,
        providers: list[MarketDataProvider],
        symbols: SymbolDirectory,
        cache: Cache | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not providers:
            raise ValueError("at least one provider is required")
        self._providers = providers
        self._symbols = symbols
        self._cache = cache or TTLCache()
        self._clock = clock

    # ---- helpers -------------------------------------------------------
    def _resolve(self, symbol: str) -> tuple[str, str]:
        info = self._symbols.get(symbol)
        if info is None:
            raise SymbolNotFound(symbol)
        return info.symbol, info.name

    def _first_success[T](self, call: Callable[[MarketDataProvider], T]) -> T:
        return first_success(self._providers, call)

    def resolve(self, symbol: str) -> str:
        """Canonical symbol (e.g. brk-b -> BRK.B). Raises SymbolNotFound if unsupported."""
        return self._resolve(symbol)[0]

    # ---- quotes --------------------------------------------------------
    def quote(self, symbol: str) -> Quote:
        sym, name = self._resolve(symbol)
        quote, stale = self._cache.get_or_fetch(
            ("quote", sym),
            QUOTE_TTL,
            lambda: self._first_success(lambda p: p.get_quote(sym)),
            fallback_on=(ProviderError,),
        )
        return quote.model_copy(update={"name": name, "stale": stale})

    def quotes(self, symbols: list[str]) -> list[Quote]:
        """Fetch several quotes in parallel; unknown or failing symbols are skipped."""

        def safe(sym: str) -> Quote | None:
            try:
                return self.quote(sym)
            except (SymbolNotFound, ProviderError):
                return None

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(safe, symbols))
        return [q for q in results if q is not None]

    def daily_bars(self, symbol: str, start: date, through: date) -> list[Bar]:
        """Daily bars from `start` through the session on `through`.

        Bars after `through` (such as today's unfinished one) are dropped, and the
        cache key includes `through`, so a cached response from earlier in a day
        is never reused once that day's session has closed.
        """
        sym, _ = self._resolve(symbol)
        bars, _ = self._cache.get_or_fetch(
            ("daily", sym, start.isoformat(), through.isoformat()),
            24 * 3600,
            lambda: self._first_success(
                lambda p: p.get_history(
                    sym, "1d", start=datetime.combine(start, datetime.min.time(), tzinfo=UTC)
                )
            ),
            fallback_on=(ProviderError,),
        )
        result: list[Bar] = [b for b in bars if market_date(b.time) <= through]
        return result

    # ---- history -------------------------------------------------------
    def history(self, symbol: str, range_: str, indicator_names: list[str]) -> History:
        sym, _ = self._resolve(symbol)
        spec = RANGES[range_]
        now = self._clock()
        start_at = fetch_start(spec, now)

        def fetch() -> tuple[list[Bar], str]:
            return self._first_success(
                lambda p: (
                    p.get_history(sym, spec.interval, period=spec.period, start=start_at),
                    p.name,
                )
            )

        (bars, source), stale = self._cache.get_or_fetch(
            ("history", sym, range_), spec.ttl, fetch, fallback_on=(ProviderError,)
        )

        series: dict[str, list[Point]] = {}
        if bars:
            close = pd.Series([b.close for b in bars], index=[b.time for b in bars], dtype=float)
            for name, values in indicators.compute(close, indicator_names).items():
                series[name] = [
                    Point(time=int(t), value=round(float(v), 4))
                    for t, v in values.items()
                    if pd.notna(v)
                ]

        # Drop warm-up bars (and indicator points) before the visible range.
        start = visible_start(spec, now)
        cutoff: int | None = int(start.timestamp()) if start else None
        if spec.sessions:
            cutoff = session_cutoff([b.time for b in bars], spec.sessions)
        if cutoff is not None:
            bars = [b for b in bars if b.time >= cutoff]
            series = {k: [p for p in pts if p.time >= cutoff] for k, pts in series.items()}

        return History(
            symbol=sym,
            range=range_,
            interval=spec.interval,
            bars=bars,
            indicators=series,
            source=source,
            stale=stale,
        )
