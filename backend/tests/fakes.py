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
        self.as_of = FIXED_NOW  # when the quoted price last traded
        self.trade_time_known = True  # False: provider gave no trade timestamp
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
            as_of=self.as_of,
            traded_at=self.as_of if self.trade_time_known else None,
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


# ---------------------------------------------------------------- Phase 2
from app.schemas.company import (  # noqa: E402
    CompanyProfile,
    FinancialStatement,
    NewsItem,
    PeriodKind,
    StatementKind,
    StatementPeriod,
    StatementRow,
)

SYMBOLS[0] = SymbolInfo(
    symbol="AAPL",
    name="Apple Inc.",
    type="stock",
    category="Information Technology",
    cik="0000320193",
)


class FakeCompanyProvider:
    def __init__(self, name: str = "fake", fail: bool = False) -> None:
        self.name = name
        self.fail = fail
        self.calls: list[tuple[str, ...]] = []

    def _check(self) -> None:
        if self.fail:
            raise ProviderError(f"{self.name} is down")

    def get_profile(self, info: SymbolInfo) -> CompanyProfile:
        self.calls.append(("profile", info.symbol))
        self._check()
        return CompanyProfile(
            symbol=info.symbol, name=info.name, type=info.type, sector="Tech", source=self.name
        )

    def get_financials(
        self, info: SymbolInfo, statement: StatementKind, period: PeriodKind
    ) -> FinancialStatement:
        self.calls.append(("financials", info.symbol, statement, period))
        self._check()
        return FinancialStatement(
            symbol=info.symbol,
            statement=statement,
            period=period,
            periods=[StatementPeriod(end=FIXED_NOW.date(), label="Jun 2026")],
            rows=[StatementRow(key="revenue", label="Revenue", values=[100.0])],
            source=self.name,
        )

    def get_news(self, symbol: str | None, limit: int) -> list[NewsItem]:
        self.calls.append(("news", symbol or ""))
        self._check()
        return [
            NewsItem(
                id=f"{symbol or 'market'}-{i}",
                headline=f"Headline {i}",
                source="Wire",
                url=f"https://example.com/{i}",
                published_at=FIXED_NOW,
            )
            for i in range(limit)
        ]


# ---------------------------------------------------------------- Phase 4
from collections.abc import Iterator  # noqa: E402
from datetime import timedelta  # noqa: E402

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db.models import Base  # noqa: E402
from app.db.session import seed  # noqa: E402

MARKET_OPEN = FIXED_NOW  # Monday Jun 15, 2026, 12:00 PM ET
MARKET_CLOSED = FIXED_NOW - timedelta(days=2)  # Saturday


def memory_sessions() -> sessionmaker[Session]:
    """A fresh in-memory database with the schema and seed data."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        seed(db)
    return factory


class Clock:
    def __init__(self, now: datetime = MARKET_OPEN) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def session_iter(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory() as db:
        yield db
