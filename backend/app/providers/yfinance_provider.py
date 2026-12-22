"""Yahoo Finance via the unofficial `yfinance` library (free, no API key).

yfinance scrapes Yahoo endpoints, so it can break without warning. Every error
is converted into ProviderError so the service layer can fall back.
"""

import logging
import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import yfinance as yf

from app.providers.base import ProviderError
from app.schemas.company import (
    CompanyProfile,
    CompanyStats,
    FinancialStatement,
    NewsItem,
    PeriodKind,
    StatementKind,
    StatementRow,
)
from app.schemas.market import Bar, Quote, SymbolInfo
from app.services.statements import (
    ANNUAL_PERIODS,
    QUARTERLY_PERIODS,
    ROWS,
    fill_derived,
    make_periods,
    prune_empty,
)

logger = logging.getLogger(__name__)


# Batch downloads: chunk size and pauses that stay under Yahoo's rate limits.
BATCH_CHUNK = 100
CHUNK_PAUSE = 1.0
RETRY_PAUSE = 10.0
_pause = time.sleep  # replaced in tests

# yf.download keeps its results in one process-wide buffer and waits until that
# buffer holds as many results as it asked for. Two downloads at once can mix
# their results, so only one batch download may run at a time.
_DOWNLOAD_LOCK = threading.Lock()


def to_yahoo_symbol(symbol: str) -> str:
    """Yahoo writes share classes with a dash: BRK.B -> BRK-B."""
    return symbol.replace(".", "-")


def _num(value: Any) -> float | None:
    """Convert to float, mapping None/NaN/garbage to None."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(result) else result


def _last_trade_time(ticker: Any) -> datetime | None:
    """When the price last traded (e.g. 4:00 PM ET after the close), if Yahoo says."""
    try:
        stamp = ticker.history_metadata.get("regularMarketTime")
        if stamp:
            return datetime.fromtimestamp(int(stamp), UTC)
    except Exception:  # metadata is best-effort
        logger.debug("No regularMarketTime available", exc_info=True)
    return None


def _int(value: Any) -> int | None:
    number = _num(value)
    return int(number) if number is not None else None


def _text(value: Any) -> str | None:
    return (str(value).strip() or None) if value else None


def profile_from_info(
    info: SymbolInfo, raw: dict[str, Any], *, fund_expense_fraction: float | None = None
) -> CompanyProfile:
    """Map yfinance `info` to our profile.

    Units: `dividendYield` and `netExpenseRatio` are already percents (0.33 = 0.33%),
    while ETF `yield` and the fund-data expense ratio are fractions (0.011 = 1.1%).
    """
    is_etf = info.type == "etf"
    dividend_yield = _num(raw.get("dividendYield"))
    if dividend_yield is None and is_etf and (fraction := _num(raw.get("yield"))) is not None:
        dividend_yield = fraction * 100
    expense_ratio = _num(raw.get("netExpenseRatio")) if is_etf else None
    if expense_ratio is None and is_etf and fund_expense_fraction is not None:
        expense_ratio = fund_expense_fraction * 100
    place = ", ".join(str(p) for p in (raw.get("city"), raw.get("state"), raw.get("country")) if p)
    return CompanyProfile(
        symbol=info.symbol,
        name=_text(raw.get("longName")) or _text(raw.get("shortName")) or info.name,
        type=info.type,
        sector=None if is_etf else _text(raw.get("sector")),
        industry=None if is_etf else _text(raw.get("industry")),
        category=_text(raw.get("category")) if is_etf else None,
        employees=_int(raw.get("fullTimeEmployees")),
        website=_text(raw.get("website")),
        headquarters=place or None,
        description=_text(raw.get("longBusinessSummary")),
        stats=CompanyStats(
            pe_ratio=_num(raw.get("trailingPE")),
            forward_pe=_num(raw.get("forwardPE")),
            eps=_num(raw.get("trailingEps")),
            dividend_yield=dividend_yield,
            beta=_num(raw.get("beta")) or _num(raw.get("beta3Year")),
            avg_volume=_int(raw.get("averageVolume")),
            shares_outstanding=_int(raw.get("sharesOutstanding")),
            expense_ratio=expense_ratio,
            fund_assets=_num(raw.get("totalAssets")) if is_etf else None,
        ),
        source="yfinance",
    )


def news_from_yahoo(raw: list[dict[str, Any]]) -> list[NewsItem]:
    """Parse both yfinance news shapes: newer {"content": {...}} and older flat items."""
    items: list[NewsItem] = []
    for entry in raw:
        c = entry.get("content") or entry
        try:
            url = (
                (c.get("canonicalUrl") or {}).get("url")
                or (c.get("clickThroughUrl") or {}).get("url")
                or c.get("link")
            )
            if c.get("pubDate"):
                published = datetime.fromisoformat(str(c["pubDate"]).replace("Z", "+00:00"))
            else:
                published = datetime.fromtimestamp(int(c["providerPublishTime"]), UTC)
            provider = c.get("provider")
            source = provider.get("displayName") if isinstance(provider, dict) else None
            items.append(
                NewsItem(
                    id=str(c.get("id") or entry.get("id") or c.get("uuid") or url),
                    headline=str(c["title"]).strip(),
                    source=source or c.get("publisher") or "Yahoo Finance",
                    url=str(url),
                    published_at=published,
                    summary=_text(c.get("summary")),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue  # skip a malformed item rather than failing the whole list
    return [i for i in items if i.url.startswith("http")]


def statement_from_frame(
    frame: Any, statement: StatementKind, limit: int
) -> tuple[list[Any], list[StatementRow]]:
    """Map a yfinance statement DataFrame (rows = line items, columns = period ends)."""
    if frame is None or frame.empty:
        return [], []
    columns = sorted(frame.columns, reverse=True)[:limit]
    rows = []
    for row in ROWS[statement]:
        name = next((n for n in row.yahoo if n in frame.index), None)
        values = [_num(frame.at[name, c]) if name else None for c in columns]
        rows.append(
            StatementRow(key=row.key, label=row.label, per_share=row.per_share, values=values)
        )
    return prune_empty([c.date() for c in columns], fill_derived(rows))


def _fund_expense_fraction(ticker: Any) -> float | None:
    """Expense ratio from Yahoo's fund data, as a fraction. Best effort: a failure
    here must not throw away an otherwise good profile."""
    try:
        operations = ticker.funds_data.fund_operations
        return _num(operations.loc["Annual Report Expense Ratio"].iloc[0])
    except Exception:
        logger.debug("No fund operations data", exc_info=True)
        return None


STATEMENT_ATTRS: dict[tuple[str, str], str] = {
    ("income", "annual"): "income_stmt",
    ("income", "quarterly"): "quarterly_income_stmt",
    ("balance", "annual"): "balance_sheet",
    ("balance", "quarterly"): "quarterly_balance_sheet",
    ("cashflow", "annual"): "cashflow",
    ("cashflow", "quarterly"): "quarterly_cashflow",
}


class YFinanceProvider:
    name = "yfinance"

    def get_quote(self, symbol: str) -> Quote:
        try:
            ticker = yf.Ticker(to_yahoo_symbol(symbol))
            info = ticker.fast_info
            price = _num(info.get("lastPrice"))
            # Regular-session close from daily bars. "previousClose" is built from
            # hourly bars that include after-hours trades, so it is only a fallback.
            prev = _num(info.get("regularMarketPreviousClose")) or _num(info.get("previousClose"))
            volume = _num(info.get("lastVolume"))
            open_ = _num(info.get("open"))
            day_high = _num(info.get("dayHigh"))
            day_low = _num(info.get("dayLow"))
            market_cap = _num(info.get("marketCap"))
            year_high = _num(info.get("yearHigh"))
            year_low = _num(info.get("yearLow"))
            currency = str(info.get("currency") or "USD")
            traded_at = _last_trade_time(ticker)
        except Exception as exc:  # yfinance raises many different exception types
            raise ProviderError(f"yfinance quote failed for {symbol}: {exc}") from exc

        if price is None:
            raise ProviderError(f"yfinance returned no price for {symbol}")

        change = price - prev if prev else 0.0
        return Quote(
            symbol=symbol,
            price=price,
            change=change,
            change_percent=(change / prev * 100) if prev else 0.0,
            previous_close=prev,
            open=open_,
            day_high=day_high,
            day_low=day_low,
            volume=int(volume) if volume is not None else None,
            market_cap=market_cap,
            year_high=year_high,
            year_low=year_low,
            currency=currency,
            as_of=traded_at or datetime.now(UTC),
            traded_at=traded_at,
            source=self.name,
        )

    def get_history(
        self,
        symbol: str,
        interval: str,
        *,
        period: str | None = None,
        start: datetime | None = None,
    ) -> list[Bar]:
        kwargs: dict[str, Any] = {"interval": interval, "auto_adjust": True, "actions": False}
        if period:
            kwargs["period"] = period
        elif start:
            kwargs["start"] = start.strftime("%Y-%m-%d")
        else:
            raise ValueError("pass period or start")

        try:
            df = yf.Ticker(to_yahoo_symbol(symbol)).history(raise_errors=True, **kwargs)
        except Exception as exc:
            raise ProviderError(f"yfinance history failed for {symbol}: {exc}") from exc

        bars: list[Bar] = []
        for ts, row in df.iterrows():
            close = _num(row.get("Close"))
            if close is None:
                continue
            bars.append(
                Bar(
                    time=int(ts.timestamp()),
                    open=_num(row.get("Open")) or close,
                    high=_num(row.get("High")) or close,
                    low=_num(row.get("Low")) or close,
                    close=close,
                    volume=int(_num(row.get("Volume")) or 0),
                )
            )
        # Every supported symbol has history, so an empty answer means Yahoo failed
        # quietly. Raising lets the cache keep serving the last good chart.
        if not bars:
            raise ProviderError(f"yfinance returned no bars for {symbol}")
        return bars

    # ---- Phase 2: profile, statements, news --------------------------------
    def get_profile(self, info: SymbolInfo) -> CompanyProfile:
        try:
            ticker = yf.Ticker(to_yahoo_symbol(info.symbol))
            raw = ticker.info
        except Exception as exc:
            raise ProviderError(f"yfinance info failed for {info.symbol}: {exc}") from exc
        if not raw or not (raw.get("longName") or raw.get("shortName")):
            raise ProviderError(f"yfinance returned no profile for {info.symbol}")
        fund_expense = None
        if info.type == "etf" and _num(raw.get("netExpenseRatio")) is None:
            fund_expense = _fund_expense_fraction(ticker)
        return profile_from_info(info, raw, fund_expense_fraction=fund_expense)

    def get_financials(
        self, info: SymbolInfo, statement: StatementKind, period: PeriodKind
    ) -> FinancialStatement:
        attr = STATEMENT_ATTRS[(statement, period)]
        try:
            frame = getattr(yf.Ticker(to_yahoo_symbol(info.symbol)), attr)
        except Exception as exc:
            raise ProviderError(f"yfinance {attr} failed for {info.symbol}: {exc}") from exc
        limit = ANNUAL_PERIODS if period == "annual" else QUARTERLY_PERIODS
        ends, rows = statement_from_frame(frame, statement, limit)
        if not ends:
            raise ProviderError(f"yfinance returned no {attr} for {info.symbol}")
        return FinancialStatement(
            symbol=info.symbol,
            statement=statement,
            period=period,
            periods=make_periods(ends),
            rows=rows,
            source=self.name,
        )

    def get_news(self, symbol: str | None, limit: int) -> list[NewsItem]:
        """Company news, or market news (via SPY) when symbol is None."""
        try:
            # `.news` always asks Yahoo for 10 items; get_news takes a count.
            raw = yf.Ticker(to_yahoo_symbol(symbol or "SPY")).get_news(count=limit) or []
        except Exception as exc:
            raise ProviderError(f"yfinance news failed: {exc}") from exc
        items = news_from_yahoo(raw)
        if not items:
            raise ProviderError("yfinance returned no news")
        return sorted(items, key=lambda i: i.published_at, reverse=True)[:limit]

    # ---- Phase 3: many symbols at once --------------------------------------
    def get_daily_bars(
        self, symbols: list[str], period: str, *, dividend_adjusted: bool = True
    ) -> dict[str, list[Bar]]:
        """Daily bars for many symbols. Keys use our symbols.

        Yahoo rate-limits bursts ("Too Many Requests"), so symbols are fetched in
        chunks with short pauses, and any that fail are retried once after a
        longer pause. Partial results are returned; nothing at all is an error.

        `dividend_adjusted=False` returns closes adjusted for splits only, so
        returns computed from them are pure price returns (no dividends).
        """
        out: dict[str, list[Bar]] = {}
        pending = list(dict.fromkeys(symbols))
        for attempt in range(2):
            missing: list[str] = []
            for i in range(0, len(pending), BATCH_CHUNK):
                chunk = pending[i : i + BATCH_CHUNK]
                if i:
                    _pause(CHUNK_PAUSE)
                try:
                    got = self._download_chunk(chunk, period, dividend_adjusted)
                except ProviderError as exc:
                    logger.warning("Batch download chunk failed: %s", exc)
                    got = {}
                out.update(got)
                missing += [s for s in chunk if s not in got]
            if not missing or attempt == 1:
                break
            logger.info("Retrying %d symbols after a pause", len(missing))
            _pause(RETRY_PAUSE)
            pending = missing
        if not out:
            raise ProviderError("yfinance batch download returned nothing")
        return out

    def _download_chunk(
        self, symbols: list[str], period: str, dividend_adjusted: bool = True
    ) -> dict[str, list[Bar]]:
        to_ours = {to_yahoo_symbol(s): s for s in symbols}
        try:
            with _DOWNLOAD_LOCK:
                frame = yf.download(
                    list(to_ours),
                    period=period,
                    interval="1d",
                    group_by="ticker",
                    # auto_adjust=True: closes adjusted for splits and dividends.
                    # False: "Close" is adjusted for splits only.
                    auto_adjust=dividend_adjusted,
                    threads=True,
                    progress=False,
                )
        except Exception as exc:
            raise ProviderError(f"yfinance batch download failed: {exc}") from exc
        if frame is None or frame.empty:
            raise ProviderError("yfinance batch download returned nothing")

        # Batch downloads come back with dates but no time zone. A naive midnight
        # would be read as UTC (the evening before in New York), so pin it to ET.
        if frame.index.tz is None:
            frame.index = frame.index.tz_localize("America/New_York")

        out: dict[str, list[Bar]] = {}
        tickers = set(frame.columns.get_level_values(0))
        for yahoo, ours in to_ours.items():
            if yahoo not in tickers:
                continue
            bars = []
            for ts, row in frame[yahoo].iterrows():
                close = _num(row.get("Close"))
                if close is None:
                    continue
                bars.append(
                    Bar(
                        time=int(ts.timestamp()),
                        open=_num(row.get("Open")) or close,
                        high=_num(row.get("High")) or close,
                        low=_num(row.get("Low")) or close,
                        close=close,
                        volume=int(_num(row.get("Volume")) or 0),
                    )
                )
            if bars:
                out[ours] = bars
        if not out:
            raise ProviderError("yfinance batch download had no usable bars")
        return out

    # ---- Phase 5: fundamentals for the screener -----------------------------
    def get_fundamentals(self, symbols: list[str]) -> dict[str, dict[str, float | None]]:
        """Market cap, P/E, dividend yield, beta, and average volume per symbol.

        One Yahoo request per symbol (about 36 s for the S&P 500 with 4 at a
        time). Symbols that fail (often Yahoo's rate limit) are retried once
        after a pause, two at a time; any still failing are left out and the
        caller keeps their older values.
        """

        def one(symbol: str) -> tuple[str, dict[str, float | None] | None]:
            try:
                info = yf.Ticker(to_yahoo_symbol(symbol)).info or {}
            except Exception:
                logger.debug("Fundamentals failed for %s", symbol, exc_info=True)
                return symbol, None
            if not info:
                return symbol, None
            return symbol, {
                "market_cap": _num(info.get("marketCap")),
                "pe_ratio": _num(info.get("trailingPE")),
                "forward_pe": _num(info.get("forwardPE")),
                # dividendYield is already a percent (0.33 = 0.33%)
                "dividend_yield": _num(info.get("dividendYield")),
                "beta": _num(info.get("beta")),
                "avg_volume": _num(info.get("averageVolume")),
            }

        found: dict[str, dict[str, float | None]] = {}
        pending = list(symbols)
        for attempt, workers in enumerate((4, 2)):
            if attempt:
                logger.info("Retrying fundamentals for %d symbols after a pause", len(pending))
                _pause(RETRY_PAUSE)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(one, pending))
            found.update({sym: data for sym, data in results if data is not None})
            pending = [sym for sym, data in results if data is None]
            if not pending:
                break
        if not found:
            raise ProviderError("yfinance returned no fundamentals")
        return found
