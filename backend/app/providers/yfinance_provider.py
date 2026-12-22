"""Yahoo Finance via the unofficial `yfinance` library (free, no API key).

yfinance scrapes Yahoo endpoints, so it can break without warning. Every error
is converted into ProviderError so the service layer can fall back.
"""

import logging
import math
from datetime import UTC, datetime
from typing import Any

import yfinance as yf

from app.providers.base import ProviderError
from app.schemas.market import Bar, Quote

logger = logging.getLogger(__name__)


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


def _last_trade_time(ticker: Any) -> datetime:
    """When the price last traded (e.g. 4:00 PM ET after the close), not when we fetched it."""
    try:
        stamp = ticker.history_metadata.get("regularMarketTime")
        if stamp:
            return datetime.fromtimestamp(int(stamp), UTC)
    except Exception:  # metadata is best-effort
        logger.debug("No regularMarketTime available", exc_info=True)
    return datetime.now(UTC)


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
            as_of = _last_trade_time(ticker)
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
            as_of=as_of,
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
