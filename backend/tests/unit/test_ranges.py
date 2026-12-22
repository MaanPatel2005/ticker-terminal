from datetime import UTC, datetime

from app.services.ranges import MARKET_TZ, RANGES, fetch_start, session_cutoff, visible_start

# Noon Eastern on June 16
NOW = datetime(2026, 6, 16, 16, 0, tzinfo=UTC)


def test_all_ranges_have_a_way_to_fetch() -> None:
    for name, spec in RANGES.items():
        assert spec.period or spec.days or spec.ytd, name


def test_ytd_starts_at_midnight_eastern_on_january_first() -> None:
    assert visible_start(RANGES["YTD"], NOW) == datetime(2026, 1, 1, tzinfo=MARKET_TZ)


def test_day_based_ranges_start_at_midnight_eastern() -> None:
    # Regression: a UTC cutoff with the time of day dropped the first daily bar.
    assert visible_start(RANGES["3M"], NOW) == datetime(2026, 3, 16, tzinfo=MARKET_TZ)


def test_market_date_is_used_late_in_the_evening() -> None:
    # 11 PM Eastern on June 15 is already June 16 in UTC.
    late = datetime(2026, 6, 16, 3, 0, tzinfo=UTC)
    assert visible_start(RANGES["1Y"], late) == datetime(2025, 6, 15, tzinfo=MARKET_TZ)


def test_fetch_start_includes_warmup() -> None:
    spec = RANGES["1Y"]
    start = visible_start(spec, NOW)
    assert start is not None
    assert (start - fetch_start(spec, NOW)).days == spec.warmup_days  # type: ignore[operator]


def test_period_based_ranges_have_no_date_start() -> None:
    assert visible_start(RANGES["1D"], NOW) is None
    assert fetch_start(RANGES["ALL"], NOW) is None


def test_session_cutoff_keeps_the_last_sessions() -> None:
    mon = int(datetime(2026, 6, 15, 9, 30, tzinfo=MARKET_TZ).timestamp())
    fri = int(datetime(2026, 6, 12, 15, 55, tzinfo=MARKET_TZ).timestamp())
    thu = int(datetime(2026, 6, 11, 10, 0, tzinfo=MARKET_TZ).timestamp())

    assert session_cutoff([thu, fri, mon], 1) == int(
        datetime(2026, 6, 15, tzinfo=MARKET_TZ).timestamp()
    )
    assert session_cutoff([thu, fri, mon], 2) == int(
        datetime(2026, 6, 12, tzinfo=MARKET_TZ).timestamp()
    )
    assert session_cutoff([thu], 5) == int(datetime(2026, 6, 11, tzinfo=MARKET_TZ).timestamp())
    assert session_cutoff([], 1) is None
