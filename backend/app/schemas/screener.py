"""Request and response models for the stock screener."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Numeric columns that can be filtered with a min/max range and sorted.
ScreenerField = Literal[
    "price",
    "market_cap",
    "pe_ratio",
    "forward_pe",
    "dividend_yield",
    "beta",
    "avg_volume",
    "change_1d",
    "change_1w",
    "change_1m",
    "change_3m",
    "change_ytd",
    "change_1y",
    "from_high",
]
SortField = Literal["symbol", "name", "sector"] | ScreenerField


class Range(BaseModel):
    min: float | None = None
    max: float | None = None


class ScreenerFilters(BaseModel):
    sectors: list[str] = Field(default_factory=list, max_length=11)
    ranges: dict[ScreenerField, Range] = Field(default_factory=dict)


class ScreenerQuery(ScreenerFilters):
    sort: SortField = "market_cap"
    descending: bool = True
    limit: int = Field(default=100, ge=1, le=600)
    offset: int = Field(default=0, ge=0)


class ScreenerRowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    name: str
    sector: str
    price: float
    market_cap: float | None
    pe_ratio: float | None
    forward_pe: float | None
    dividend_yield: float | None
    beta: float | None
    avg_volume: float | None
    change_1d: float | None
    change_1w: float | None
    change_1m: float | None
    change_3m: float | None
    change_ytd: float | None
    change_1y: float | None
    high_52w: float | None
    low_52w: float | None
    from_high: float | None


class ScreenerResult(BaseModel):
    as_of: datetime | None
    total: int  # rows matching the filters, before limit/offset
    rows: list[ScreenerRowOut]


class ScreenerStatus(BaseModel):
    as_of: datetime | None
    count: int
    building: bool
    last_error: str | None


class SavedScreenIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    filters: ScreenerFilters


class SavedScreenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    filters: ScreenerFilters
    created_at: datetime
