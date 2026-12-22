"""Test doubles shared across tests."""

from datetime import UTC, datetime

from app.providers.base import ProviderError
from app.schemas.market import Bar, Quote, SymbolInfo
from app.services.symbols import SymbolDirectory

FIXED_NOW = datetime(2026, 6, 15, 16, 0, tzinfo=UTC)

SYMBOLS = [
    SymbolInfo(symbol="AAPL", name="Apple Inc.", type="stock", category="Information Technology"),
    SymbolInfo(symbol="AMZN", name="Amazon", type="stock", category="Consumer Discretionary"),
    SymbolInfo(symbol="A", name="Agilent Technologies", type="stock", category="Health Care"),
    SymbolInfo(symbol="BRK.B", name="Berkshire Hathaway", type="stock", category="Financials"),
    SymbolInfo(symbol="MSFT", name="Microsoft", type="stock", category="Information Technology"),
    SymbolInfo(symbol="SPY", name="SPDR S&P 500 ETF Trust", type="etf", category="Broad market"),
]


def directory() -> SymbolDirectory:
    return SymbolDirectory(SYMBOLS)


def make_bars(closes: list[float], start: int, step: int = 86400) -> list[Bar]:
    return [
        Bar(time=start + i * step, open=c, high=c + 1, low=c - 1, close=c, volume=1000)
        for i, c in enumerate(closes)
    ]


class FakeProvider:
    """Records calls and returns canned data, or raises ProviderError when `fail` is set."""

    def __init__(self, name: str = "fake", price: float = 100.0, fail: bool = False) -> None:
        self.name = name
        self.price = price
        self.fail = fail
        self.bars: list[Bar] = make_bars([10, 11, 12], int(FIXED_NOW.timestamp()) - 900, step=300)
        self.quote_calls: list[str] = []
        self.history_calls: list[dict[str, object]] = []

    def get_quote(self, symbol: str) -> Quote:
        self.quote_calls.append(symbol)
        if self.fail:
            raise ProviderError(f"{self.name} is down")
        return Quote(
            symbol=symbol,
            price=self.price,
            change=1.0,
            change_percent=1.0,
            previous_close=self.price - 1,
            as_of=FIXED_NOW,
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
        self.history_calls.append(
            {"symbol": symbol, "interval": interval, "period": period, "start": start}
        )
        if self.fail:
            raise ProviderError(f"{self.name} is down")
        return self.bars
