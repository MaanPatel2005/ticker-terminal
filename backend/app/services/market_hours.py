"""NYSE trading sessions: open, pre-market, after-hours, or closed.

Uses the official exchange calendar (holidays and early closes included) from
pandas-market-calendars. Extended hours: 4:00-9:30 AM and 4:00-8:00 PM ET.
"""

from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache

import pandas_market_calendars as mcal

from app.schemas.overview import MarketStatus, SessionState
from app.services.ranges import MARKET_TZ

PRE_MARKET_START = time(4, 0)
AFTER_HOURS_END = time(20, 0)
REGULAR_CLOSE = time(16, 0)


@lru_cache(maxsize=16)
def _sessions(around: date) -> list[tuple[datetime, datetime]]:
    """Regular sessions from a week before to three weeks after `around` (UTC)."""
    schedule = mcal.get_calendar("NYSE").schedule(
        start_date=around - timedelta(days=7), end_date=around + timedelta(days=21)
    )
    return [
        (row.market_open.to_pydatetime(), row.market_close.to_pydatetime())
        for row in schedule.itertuples()
    ]


def market_status(now: datetime | None = None) -> MarketStatus:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    local = now.astimezone(MARKET_TZ)
    sessions = _sessions(local.date())

    today = next((s for s in sessions if s[0].astimezone(MARKET_TZ).date() == local.date()), None)
    upcoming = [s for s in sessions if s[0] > now]
    next_open = upcoming[0][0] if upcoming else None

    state: SessionState
    if today and today[0] <= now < today[1]:
        state = "open"
        next_close: datetime | None = today[1]
    else:
        next_close = upcoming[0][1] if upcoming else None
        if today and now < today[0] and local.time() >= PRE_MARKET_START:
            state = "pre"
        elif today and now >= today[1] and local.time() < AFTER_HOURS_END:
            state = "post"
        else:
            state = "closed"

    early = bool(today and today[1].astimezone(MARKET_TZ).time() < REGULAR_CLOSE)
    return MarketStatus(
        state=state,
        is_open=state == "open",
        now=now,
        next_open=next_open,
        next_close=next_close,
        early_close=early,
    )
