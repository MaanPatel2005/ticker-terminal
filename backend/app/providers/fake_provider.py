"""Made-up market data for end-to-end tests and offline demos (DATA_PROVIDER=fake).

Every symbol gets a stable base price derived from its name, so runs are
repeatable, plus a slow drift over the day so live updates have something to
show. Nothing here is real market data, and it never calls the network.
"""

import math
import zlib
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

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
from app.schemas.overview import EconPoint
from app.services.market_hours import session_opens
from app.services.statements import ROWS, make_periods

DAY = 86400


def _seed(symbol: str) -> int:
    return zlib.crc32(symbol.encode())


def base_price(symbol: str) -> float:
    """A stable price between $20 and $520 per symbol (indexes get index-like levels)."""
    if symbol.startswith("^"):
        return {"^VIX": 16.0}.get(symbol, 1000 + _seed(symbol) % 9000)
    return 20 + _seed(symbol) % 50_000 / 100


def price_at(symbol: str, moment: datetime) -> float:
    """Base price plus a slow wave: about +-3% over weeks and +-0.5% within a day."""
    seconds = moment.timestamp()
    phase = _seed(symbol) % 360
    slow = 0.03 * math.sin(seconds / (12 * DAY) + phase)
    fast = 0.005 * math.sin(seconds / 1800 + phase)
    return round(base_price(symbol) * (1 + slow + fast), 2)


class FakeDataProvider:
    name = "fake"

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock() if self._clock else datetime.now(UTC)

    # ---- quotes and history -------------------------------------------
    def get_quote(self, symbol: str) -> Quote:
        now = self._now()
        price = price_at(symbol, now)
        previous = price_at(symbol, now - timedelta(days=1))
        change = round(price - previous, 2)
        return Quote(
            symbol=symbol,
            price=price,
            change=change,
            change_percent=change / previous * 100,
            previous_close=previous,
            open=round((price + previous) / 2, 2),
            day_high=round(max(price, previous) * 1.004, 2),
            day_low=round(min(price, previous) * 0.996, 2),
            volume=1_000_000 + _seed(symbol) % 9_000_000,
            market_cap=base_price(symbol) * (1e9 + _seed(symbol) % 9_000_000_000),
            year_high=round(base_price(symbol) * 1.25, 2),
            year_low=round(base_price(symbol) * 0.8, 2),
            as_of=now,
            traded_at=now,
            source=self.name,
        )

    def _bars(self, symbol: str, start: datetime, step: int, count: int) -> list[Bar]:
        return self._bars_at(
            symbol, [start + timedelta(seconds=i * step) for i in range(count)], step
        )

    def _bars_at(self, symbol: str, moments: list[datetime], step: int = DAY) -> list[Bar]:
        bars = []
        for i, moment in enumerate(moments):
            close = price_at(symbol, moment)
            open_ = price_at(symbol, moment - timedelta(seconds=step))
            bars.append(
                Bar(
                    time=int(moment.timestamp()),
                    open=open_,
                    high=round(max(open_, close) * 1.002, 2),
                    low=round(min(open_, close) * 0.998, 2),
                    close=close,
                    volume=100_000 + (_seed(symbol) + i * 7919) % 900_000,
                )
            )
        return bars

    def get_history(
        self,
        symbol: str,
        interval: str,
        *,
        period: str | None = None,
        start: datetime | None = None,
    ) -> list[Bar]:
        now = self._now()
        step = {"5m": 300, "15m": 900, "1h": 3600, "1d": DAY, "1wk": 7 * DAY, "1mo": 30 * DAY}.get(
            interval, DAY
        )
        span = {"1d": 5 * DAY, "5d": 30 * DAY, "1mo": 90 * DAY, "max": 20 * 365 * DAY}
        begin = start or now - timedelta(seconds=span.get(period or "", 365 * DAY))
        if step == DAY:
            # Daily bars only exist for real trading sessions, like the live data.
            return self._bars_at(symbol, self._sessions(begin.date(), now))
        count = max(2, min(5000, int((now - begin).total_seconds() // step)))
        return self._bars(symbol, now - timedelta(seconds=step * count), step, count)

    def get_daily_bars(
        self, symbols: list[str], period: str, *, dividend_adjusted: bool = True
    ) -> dict[str, list[Bar]]:
        count = {"5d": 5, "1y": 252, "2y": 504}.get(period, 252)
        now = self._now()
        # One bar per NYSE session (no weekends or holidays), like Yahoo's data,
        # including today's unfinished session once it has opened.
        moments = self._sessions(now.date() - timedelta(days=count * 3 // 2 + 10), now)[-count:]
        return {s: self._bars_at(s, moments) for s in symbols}

    @staticmethod
    def _sessions(start: date, now: datetime) -> list[datetime]:
        return [t for t in session_opens(start, now.date()) if t <= now]

    # ---- company data -------------------------------------------------
    def get_profile(self, info: SymbolInfo) -> CompanyProfile:
        seed = _seed(info.symbol)
        return CompanyProfile(
            symbol=info.symbol,
            name=info.name,
            type=info.type,
            sector=None if info.type == "etf" else info.category,
            industry=None if info.type == "etf" else "Example industry",
            category=info.category if info.type == "etf" else None,
            employees=None if info.type == "etf" else 1_000 + seed % 200_000,
            website="https://example.com",
            headquarters=None if info.type == "etf" else "Example City, United States",
            description=f"{info.name} (demo data). This is made-up information for testing.",
            stats=CompanyStats(
                pe_ratio=8 + seed % 4000 / 100,
                forward_pe=7 + seed % 3500 / 100,
                eps=1 + seed % 1500 / 100,
                dividend_yield=seed % 500 / 100,
                beta=0.4 + seed % 150 / 100,
                avg_volume=2_000_000 + seed % 20_000_000,
                expense_ratio=0.03 + seed % 50 / 100 if info.type == "etf" else None,
            ),
            source=self.name,
        )

    def get_financials(
        self, info: SymbolInfo, statement: StatementKind, period: PeriodKind
    ) -> FinancialStatement:
        count = 4 if period == "annual" else 6
        months = 12 if period == "annual" else 3
        today = date.today()
        ends = [
            date(today.year - 1, 12, 31) - timedelta(days=30 * months * i) for i in range(count)
        ]
        scale = 1e9 + _seed(info.symbol) % 100_000_000_000
        rows = [
            StatementRow(
                key=row.key,
                label=row.label,
                per_share=row.per_share,
                values=[
                    round(
                        (5 + i)
                        * (-1 if row.outflow else 1)
                        * (1 if row.per_share else scale / (n + 1)),
                        2,
                    )
                    for n, _ in enumerate(ends)
                ],
            )
            for i, row in enumerate(ROWS[statement])
        ]
        return FinancialStatement(
            symbol=info.symbol,
            statement=statement,
            period=period,
            periods=make_periods(ends),
            rows=rows,
            source=self.name,
        )

    def get_fundamentals(self, symbols: list[str]) -> dict[str, dict[str, float | None]]:
        return {
            s: {
                "market_cap": base_price(s) * (1e9 + _seed(s) % 9_000_000_000),
                "pe_ratio": 8 + _seed(s) % 4000 / 100,
                "forward_pe": 7 + _seed(s) % 3500 / 100,
                "dividend_yield": _seed(s) % 500 / 100,
                "beta": 0.4 + _seed(s) % 150 / 100,
                "avg_volume": None,
            }
            for s in symbols
        }

    def get_news(self, symbol: str | None, limit: int) -> list[NewsItem]:
        now = self._now()
        about = symbol or "the market"
        return [
            NewsItem(
                id=f"fake-{symbol or 'market'}-{i}",
                headline=f"Demo headline {i + 1} about {about}",
                source="Demo Wire",
                url=f"https://example.com/news/{symbol or 'market'}/{i + 1}",
                published_at=now - timedelta(hours=i + 1),
            )
            for i in range(min(limit, 8))
        ]


class FakeEconProvider:
    name = "fake"

    def get_series(self, series_id: str, start: date) -> list[EconPoint]:
        base = 1 + _seed(series_id) % 500 / 100
        daily = series_id.startswith("DGS") or series_id == "T10Y2Y"
        step = timedelta(days=1 if daily else 30)
        points, day, i = [], start, 0
        today = date.today()
        while day <= today:
            if not daily or day.weekday() < 5:
                points.append(EconPoint(date=day, value=round(base + 0.5 * math.sin(i / 20), 2)))
            day += step
            i += 1
        return points
