"""How each chart range maps to a provider request and to the visible window.

Two details matter for correct numbers:
- Cutoffs are computed in market time (America/New_York), because Yahoo stamps
  daily bars at exchange-local midnight. A UTC cutoff can drop the first day.
- Every range fetches extra "warm-up" history before what is shown, so long
  indicators (SMA 200, MACD) have values from the first visible bar.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MARKET_TZ = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class RangeSpec:
    interval: str  # bar size, e.g. "5m", "1d"
    ttl: int  # cache seconds
    # Visible window: either calendar days back, year-to-date, the last N
    # trading sessions, or everything.
    days: int | None = None
    ytd: bool = False
    sessions: int | None = None
    # What to ask the provider for: a period shorthand ("5d", "max") or a
    # start date `warmup_days` before the visible window.
    period: str | None = None
    warmup_days: int = 0


RANGES: dict[str, RangeSpec] = {
    # Intraday: fetch a few extra sessions, show only the latest ones.
    "1D": RangeSpec(interval="5m", ttl=60, sessions=1, period="5d"),
    "1W": RangeSpec(interval="15m", ttl=300, sessions=5, period="1mo"),
    "1M": RangeSpec(interval="1h", ttl=900, days=31, warmup_days=45),
    # Daily: ~220 trading days of warm-up covers SMA 200 and MACD.
    "3M": RangeSpec(interval="1d", ttl=3600, days=92, warmup_days=320),
    "YTD": RangeSpec(interval="1d", ttl=3600, ytd=True, warmup_days=320),
    "1Y": RangeSpec(interval="1d", ttl=3600, days=365, warmup_days=320),
    # Weekly: 200 weeks of warm-up for SMA 200.
    "5Y": RangeSpec(interval="1wk", ttl=6 * 3600, days=5 * 365, warmup_days=1450),
    # Monthly bars since listing. No earlier data exists to warm up with.
    "ALL": RangeSpec(interval="1mo", ttl=12 * 3600, period="max"),
}


def market_date(ts: int | datetime) -> date:
    moment = datetime.fromtimestamp(ts, UTC) if isinstance(ts, int) else ts
    return moment.astimezone(MARKET_TZ).date()


def _market_midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=MARKET_TZ)


def visible_start(spec: RangeSpec, now: datetime | None = None) -> datetime | None:
    """Midnight (market time) of the first calendar day shown, if the range is date-based."""
    today = market_date(now or datetime.now(UTC))
    if spec.ytd:
        return _market_midnight(date(today.year, 1, 1))
    if spec.days is not None:
        return _market_midnight(today - timedelta(days=spec.days))
    return None


def fetch_start(spec: RangeSpec, now: datetime | None = None) -> datetime | None:
    start = visible_start(spec, now)
    return start - timedelta(days=spec.warmup_days) if start else None


def session_cutoff(times: list[int], sessions: int) -> int | None:
    """Timestamp of the first bar in the last `sessions` trading days."""
    days = sorted({market_date(t) for t in times})
    if not days:
        return None
    first_day = days[-sessions] if len(days) >= sessions else days[0]
    return int(_market_midnight(first_day).timestamp())
