from datetime import UTC, datetime

from app.services.ranges import RANGES, visible_start

NOW = datetime(2026, 6, 15, tzinfo=UTC)


def test_all_ranges_have_a_way_to_fetch() -> None:
    for name, spec in RANGES.items():
        assert spec.period or spec.days or spec.ytd, name


def test_ytd_starts_on_january_first() -> None:
    assert visible_start(RANGES["YTD"], NOW) == datetime(2026, 1, 1, tzinfo=UTC)


def test_day_based_range() -> None:
    assert visible_start(RANGES["1Y"], NOW) == datetime(2025, 6, 15, tzinfo=UTC)


def test_period_based_range_has_no_start() -> None:
    assert visible_start(RANGES["1D"], NOW) is None
