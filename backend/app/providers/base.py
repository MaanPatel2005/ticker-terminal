"""The contract every market data provider implements.

The rest of the app only talks to this interface, so a broken or rate-limited
provider can be swapped or used as a fallback without touching other code.
"""

from datetime import datetime
from typing import Protocol

from app.schemas.market import Bar, Quote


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
