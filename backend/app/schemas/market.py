"""Response models for market data endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SymbolType = Literal["stock", "etf"]


class SymbolInfo(BaseModel):
    model_config = {"str_strip_whitespace": True}

    symbol: str
    name: str
    type: SymbolType
    category: str  # GICS sector for stocks, a category like "Bonds" for ETFs
    cik: str | None = None  # SEC company ID (stocks only), used for EDGAR filings


class Quote(BaseModel):
    symbol: str
    name: str | None = None
    price: float
    change: float
    change_percent: float
    previous_close: float | None = None
    open: float | None = None
    day_high: float | None = None
    day_low: float | None = None
    volume: int | None = None
    market_cap: float | None = None
    year_high: float | None = None
    year_low: float | None = None
    currency: str = "USD"
    as_of: datetime  # trade time when known, otherwise when the quote was fetched
    traded_at: datetime | None = None  # trade time reported by the provider, if any
    source: str
    delayed: bool = True
    stale: bool = False  # True when served from cache because providers failed


class Bar(BaseModel):
    """One OHLCV candle. `time` is a Unix timestamp in seconds (UTC)."""

    time: int
    open: float
    high: float
    low: float
    close: float
    volume: int


class Point(BaseModel):
    time: int
    value: float


class History(BaseModel):
    symbol: str
    range: str
    interval: str
    bars: list[Bar]
    indicators: dict[str, list[Point]]
    source: str
    stale: bool = False
