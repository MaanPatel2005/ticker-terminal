"""NYSE trading sessions: open, pre-market, after-hours, or closed.

Uses the official exchange calendar (holidays and early closes included) from
pandas-market-calendars, including each day's extended-hours window: normally
4:00-9:30 AM and 4:00-8:00 PM ET, but shorter on early-close days (for example
after hours ends at 5:00 PM on Christmas Eve).
"""

from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from typing import NamedTuple

import pandas_market_calendars as mcal

from app.schemas.overview import MarketStatus, SessionState
from app.services.ranges import MARKET_TZ

REGULAR_CLOSE_HOUR = 16


class Session(NamedTuple):
    pre: datetime
    open: datetime
    close: datetime
    post: datetime


@lru_cache(maxsize=16)
def _sessions(around: date) -> list[Session]:
    """Sessions from a week before to three weeks after `around` (UTC times)."""
    schedule = mcal.get_calendar("NYSE").schedule(
        start_date=around - timedelta(days=7),
        end_date=around + timedelta(days=21),
        start="pre",
        end="post",
    )
    return [
        Session(
            row.pre.to_pydatetime(),
            row.market_open.to_pydatetime(),
            row.market_close.to_pydatetime(),
            row.post.to_pydatetime(),
        )
        for row in schedule.itertuples()
    ]


@lru_cache(maxsize=32)
def session_opens(start: date, end: date) -> tuple[datetime, ...]:
    """Opening times (UTC) of every regular NYSE session from start to end, inclusive."""
    schedule = mcal.get_calendar("NYSE").schedule(start_date=start, end_date=end)
    return tuple(t.to_pydatetime() for t in schedule.market_open)


def market_status(now: datetime | None = None) -> MarketStatus:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    local = now.astimezone(MARKET_TZ)
    sessions = _sessions(local.date())

    today = next((s for s in sessions if s.open.astimezone(MARKET_TZ).date() == local.date()), None)
    upcoming = [s for s in sessions if s.open > now]
    next_open = upcoming[0].open if upcoming else None

    state: SessionState
    if today and today.open <= now < today.close:
        state = "open"
        next_close: datetime | None = today.close
    else:
        next_close = upcoming[0].close if upcoming else None
        if today and today.pre <= now < today.open:
            state = "pre"
        elif today and today.close <= now < today.post:
            state = "post"
        else:
            state = "closed"

    early = bool(today and today.close.astimezone(MARKET_TZ).hour < REGULAR_CLOSE_HOUR)
    return MarketStatus(
        state=state,
        is_open=state == "open",
        now=now,
        next_open=next_open,
        next_close=next_close,
        early_close=early,
    )


def order_session(now: datetime | None = None) -> Session | None:
    """The regular session an order placed at `now` trades in.

    During or before today's session: today's. After the close (or on a
    weekend or holiday): the next session.
    """
    now = (now or datetime.now(UTC)).astimezone(UTC)
    for session in _sessions(now.astimezone(MARKET_TZ).date()):
        if now < session.close:
            return session
    return None


def current_session_open(now: datetime | None = None) -> datetime | None:
    """Open time of the session in progress, or None while the market is closed."""
    session = order_session(now)
    now = (now or datetime.now(UTC)).astimezone(UTC)
    if session and session.open <= now < session.close:
        return session.open
    return None


def last_closed_session(now: datetime | None = None) -> Session | None:
    """The most recent regular session that has already closed."""
    now = (now or datetime.now(UTC)).astimezone(UTC)
    closed = [s for s in _sessions(now.astimezone(MARKET_TZ).date()) if s.close <= now]
    return closed[-1] if closed else None
