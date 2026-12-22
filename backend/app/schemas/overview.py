"""Response models for the market overview and economic data."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

SessionState = Literal["pre", "open", "post", "closed"]


class MarketStatus(BaseModel):
    state: SessionState
    is_open: bool
    now: datetime
    next_open: datetime | None
    next_close: datetime | None
    early_close: bool = False


class SectorPerformance(BaseModel):
    symbol: str
    name: str
    price: float
    returns: dict[str, float | None]  # "1D", "1W", "1M", "YTD" -> percent


class StockMove(BaseModel):
    symbol: str
    name: str
    sector: str
    price: float
    change_percent: float
    volume: int


class Breadth(BaseModel):
    advancers: int
    decliners: int
    unchanged: int


class MarketSnapshot(BaseModel):
    as_of: datetime  # when the snapshot was built
    session_date: date  # trading day of the latest bar
    refreshing: bool = False  # a newer snapshot is being built in the background
    breadth: Breadth
    gainers: list[StockMove]
    losers: list[StockMove]
    most_active: list[StockMove]
    stocks: list[StockMove]  # every S&P 500 stock, for the heat map


class EconPoint(BaseModel):
    date: date
    value: float


class EconSeries(BaseModel):
    id: str
    title: str
    units: str
    frequency: str
    points: list[EconPoint]
    latest: EconPoint | None
    previous: EconPoint | None
    source: str


class YieldPoint(BaseModel):
    tenor: str  # "3M", "10Y"
    months: int
    value: float | None


class YieldCurve(BaseModel):
    label: str  # "Latest", "1 month ago", "1 year ago"
    date: date
    points: list[YieldPoint]


class YieldCurves(BaseModel):
    curves: list[YieldCurve]
    source: str
