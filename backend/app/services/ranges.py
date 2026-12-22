"""How each chart range maps to a provider request."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True)
class RangeSpec:
    interval: str  # bar size, e.g. "5m", "1d"
    ttl: int  # cache seconds
    period: str | None = None  # provider shorthand ("1d", "5d", "max")
    days: int | None = None  # or: calendar days back from today
    ytd: bool = False
    # Extra calendar days fetched before the range so long indicators
    # (SMA 200) have enough history on the first visible bar.
    warmup_days: int = 0


DAILY_WARMUP = 320  # ~220 trading days covers SMA 200 and MACD

RANGES: dict[str, RangeSpec] = {
    "1D": RangeSpec(interval="5m", ttl=60, period="1d"),
    "1W": RangeSpec(interval="15m", ttl=300, period="5d"),
    "1M": RangeSpec(interval="1h", ttl=900, period="1mo"),
    "3M": RangeSpec(interval="1d", ttl=3600, days=92, warmup_days=DAILY_WARMUP),
    "YTD": RangeSpec(interval="1d", ttl=3600, ytd=True, warmup_days=DAILY_WARMUP),
    "1Y": RangeSpec(interval="1d", ttl=3600, days=365, warmup_days=DAILY_WARMUP),
    "5Y": RangeSpec(interval="1wk", ttl=6 * 3600, days=5 * 365),
    "ALL": RangeSpec(interval="1mo", ttl=12 * 3600, period="max"),
}


def visible_start(spec: RangeSpec, now: datetime | None = None) -> datetime | None:
    """First moment shown on the chart, or None for period-based ranges."""
    now = now or datetime.now(UTC)
    if spec.ytd:
        return datetime(now.year, 1, 1, tzinfo=UTC)
    if spec.days is not None:
        return now - timedelta(days=spec.days)
    return None
