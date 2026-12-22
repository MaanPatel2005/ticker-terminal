"""The contract every market data provider implements.

The rest of the app only talks to this interface, so a broken or rate-limited
provider can be swapped or used as a fallback without touching other code.
"""

from datetime import date, datetime
from typing import Protocol

from app.schemas.company import (
    CompanyProfile,
    FinancialStatement,
    NewsItem,
    PeriodKind,
    StatementKind,
)
from app.schemas.market import Bar, Quote, SymbolInfo
from app.schemas.overview import EconPoint


class ProviderError(Exception):
    """A provider could not return data (network error, rate limit, outage...)."""


class MarketDataProvider(Protocol):
    name: str

    def get_quote(self, symbol: str) -> Quote: ...

    def get_history(
        self,
        symbol: str,
        interval: str,
        *,
        period: str | None = None,
        start: datetime | None = None,
    ) -> list[Bar]:
        """Return bars oldest-first. Pass either `period` (e.g. "1d") or `start`."""
        ...


class ProfileProvider(Protocol):
    name: str

    def get_profile(self, info: SymbolInfo) -> CompanyProfile: ...


class FinancialsProvider(Protocol):
    name: str

    def get_financials(
        self, info: SymbolInfo, statement: StatementKind, period: PeriodKind
    ) -> FinancialStatement: ...


class NewsProvider(Protocol):
    name: str

    def get_news(self, symbol: str | None, limit: int) -> list[NewsItem]:
        """Company news, or general market news when symbol is None. Newest first."""
        ...


class BatchBarsProvider(Protocol):
    name: str

    def get_quote(self, symbol: str) -> Quote: ...

    def get_daily_bars(self, symbols: list[str], period: str) -> dict[str, list[Bar]]: ...


class EconProvider(Protocol):
    name: str

    def get_series(self, series_id: str, start: date) -> list[EconPoint]:
        """Observations from `start` onward, oldest first. Missing values are skipped."""
        ...


class ScreenerDataProvider(Protocol):
    name: str

    def get_daily_bars(
        self, symbols: list[str], period: str, *, dividend_adjusted: bool = True
    ) -> dict[str, list[Bar]]: ...

    def get_fundamentals(self, symbols: list[str]) -> dict[str, dict[str, float | None]]: ...
