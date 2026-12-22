"""Response models for company profiles, financial statements, and news."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

StatementKind = Literal["income", "balance", "cashflow"]
PeriodKind = Literal["annual", "quarterly"]


class CompanyStats(BaseModel):
    pe_ratio: float | None = None
    forward_pe: float | None = None
    eps: float | None = None
    dividend_yield: float | None = None  # percent, e.g. 0.33 means 0.33%
    beta: float | None = None
    avg_volume: int | None = None
    shares_outstanding: int | None = None
    expense_ratio: float | None = None  # ETFs, percent
    fund_assets: float | None = None  # ETFs, total assets under management


class CompanyProfile(BaseModel):
    symbol: str
    name: str
    type: Literal["stock", "etf"]
    sector: str | None = None
    industry: str | None = None
    category: str | None = None  # ETF category, e.g. "Large Blend"
    employees: int | None = None
    website: str | None = None
    headquarters: str | None = None
    description: str | None = None
    stats: CompanyStats = CompanyStats()
    source: str
    stale: bool = False


class StatementPeriod(BaseModel):
    end: date
    label: str  # e.g. "Sep 2025"


class StatementRow(BaseModel):
    key: str
    label: str
    per_share: bool = False
    values: list[float | None]  # one per period, newest first


class FinancialStatement(BaseModel):
    symbol: str
    statement: StatementKind
    period: PeriodKind
    currency: str = "USD"
    periods: list[StatementPeriod]
    rows: list[StatementRow]
    source: str
    stale: bool = False


class NewsItem(BaseModel):
    id: str
    headline: str
    source: str
    url: str
    published_at: datetime
    summary: str | None = None
