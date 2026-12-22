from datetime import datetime

import pytest

from app.services.market_hours import market_status
from app.services.ranges import MARKET_TZ


def et(*args: int) -> datetime:
    return datetime(*args, tzinfo=MARKET_TZ)


@pytest.mark.parametrize(
    ("moment", "state"),
    [
        (et(2026, 12, 21, 3, 59), "closed"),  # Monday before pre-market
        (et(2026, 12, 21, 4, 0), "pre"),
        (et(2026, 12, 21, 9, 29), "pre"),
        (et(2026, 12, 21, 9, 30), "open"),
        (et(2026, 12, 21, 15, 59), "open"),
        (et(2026, 12, 21, 16, 0), "post"),
        (et(2026, 12, 21, 20, 0), "closed"),
        (et(2026, 12, 19, 12, 0), "closed"),  # Saturday
        (et(2026, 7, 3, 12, 0), "closed"),  # Independence Day observed
    ],
)
def test_session_states(moment: datetime, state: str) -> None:
    assert market_status(moment).state == state


def test_open_market_reports_todays_close() -> None:
    status = market_status(et(2026, 12, 21, 11, 0))
    assert status.is_open
    assert status.next_close == et(2026, 12, 21, 16, 0)
    assert status.next_open == et(2026, 12, 22, 9, 30)


def test_weekend_points_to_monday_open() -> None:
    status = market_status(et(2026, 12, 19, 12, 0))
    assert status.next_open == et(2026, 12, 21, 9, 30)
    assert status.next_close == et(2026, 12, 21, 16, 0)


def test_early_close_on_christmas_eve() -> None:
    status = market_status(et(2026, 12, 24, 10, 0))
    assert status.is_open
    assert status.early_close
    assert status.next_close == et(2026, 12, 24, 13, 0)
    assert market_status(et(2026, 12, 24, 13, 30)).state == "post"


def test_after_hours_ends_at_five_on_an_early_close_day() -> None:
    # Regression: after hours was reported until 8 PM on early-close days.
    assert market_status(et(2026, 12, 24, 16, 59)).state == "post"
    assert market_status(et(2026, 12, 24, 17, 0)).state == "closed"
    assert market_status(et(2026, 12, 21, 19, 59)).state == "post"  # normal day: until 8 PM
