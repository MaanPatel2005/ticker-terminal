from datetime import date, timedelta

import pytest

from app.core.cache import TTLCache
from app.providers.base import ProviderError
from app.schemas.overview import EconPoint
from app.services.econ import (
    SERIES,
    TENORS,
    EconService,
    observation_date,
    value_on_or_before,
    year_over_year,
    years_back,
)
from tests.fakes import FIXED_NOW


def monthly(values: list[float], start: date = date(2024, 1, 1)) -> list[EconPoint]:
    out = []
    for i, v in enumerate(values):
        y, m = divmod(start.month - 1 + i, 12)
        out.append(EconPoint(date=date(start.year + y, m + 1, 1), value=v))
    return out


def test_year_over_year() -> None:
    points = monthly([100.0] * 12 + [103.0, 104.0])
    yoy = year_over_year(points)
    assert [(p.date.isoformat(), p.value) for p in yoy] == [
        ("2025-01-01", 3.0),
        ("2025-02-01", 4.0),
    ]


def test_value_on_or_before() -> None:
    points = monthly([1.0, 2.0, 3.0])
    assert value_on_or_before(points, date(2024, 2, 15)).value == 2.0  # type: ignore[union-attr]
    assert value_on_or_before(points, date(2023, 1, 1)) is None


class FakeFred:
    name = "fake-fred"

    def __init__(self, fail: set[str] | None = None) -> None:
        self.fail = fail or set()
        self.calls: list[str] = []

    def get_series(self, series_id: str, start: date) -> list[EconPoint]:
        self.calls.append(series_id)
        if series_id in self.fail:
            raise ProviderError("down")
        if series_id.startswith("DGS"):
            months = next(m for _, fred, m in TENORS if fred == series_id)
            # daily points for ~400 days, yield = 4 + months/1000, shifted up 0.5 a year ago
            # Trading days only (no weekends), like real Treasury data.
            days = [FIXED_NOW.date() - timedelta(days=d) for d in range(400, -1, -1)]
            return [
                EconPoint(
                    date=day,
                    value=round(
                        4 + months / 1000 + (0.5 if (FIXED_NOW.date() - day).days > 300 else 0), 3
                    ),
                )
                for day in days
                if day.weekday() < 5
            ]
        return monthly([100.0 + i for i in range(120)], date(2016, 7, 1))


def econ(provider: FakeFred) -> EconService:
    return EconService([provider], TTLCache(), clock=lambda: FIXED_NOW)


def test_series_metadata_and_latest() -> None:
    result = econ(FakeFred()).series("unemployment")
    assert result.title == "Unemployment rate"
    assert result.latest is not None and result.latest.value == 219.0
    assert result.previous is not None and result.previous.value == 218.0
    assert result.source == "fake-fred"


def test_cpi_is_converted_to_year_over_year() -> None:
    result = econ(FakeFred()).series("cpi")
    assert result.units == "%"
    assert result.latest is not None
    assert result.latest.value == pytest.approx((219 / 207 - 1) * 100, abs=0.01)


def test_series_cached() -> None:
    provider = FakeFred()
    service = econ(provider)
    service.series("fed_funds")
    service.series("fed_funds")
    assert provider.calls == ["FEDFUNDS"]


def test_overview_skips_failures() -> None:
    result = econ(FakeFred(fail={"UNRATE"})).overview()
    assert [s.id for s in result] == [k for k in SERIES if k != "unemployment"]
    assert all(len(s.points) <= 24 for s in result)


def test_overview_all_failing() -> None:
    with pytest.raises(ProviderError):
        econ(FakeFred(fail={s.fred_id for s in SERIES.values()})).overview()


def test_years_back_handles_leap_day() -> None:
    assert years_back(date(2028, 2, 29), 1) == date(2027, 2, 28)
    assert years_back(date(2026, 12, 22), 5) == date(2021, 12, 22)


def test_series_covers_exactly_the_selected_years() -> None:
    # Regression: 5Y started on January 1, almost a year too early.
    result = econ(FakeFred()).series("unemployment", years=5)  # FIXED_NOW is Jun 15, 2026
    assert result.points[0].date == date(2021, 7, 1)
    cpi = econ(FakeFred()).series("cpi", years=5)
    assert cpi.points[0].date == date(2021, 7, 1)  # earlier months only feed the YoY math


def test_observation_date_needs_all_tenors() -> None:
    dates = {"1M": {date(2026, 6, 10)}, "10Y": {date(2026, 6, 10), date(2026, 6, 11)}}
    assert observation_date(dates, date(2026, 6, 12)) == date(2026, 6, 10)
    assert observation_date({"1M": set(), "10Y": {date(2026, 6, 11)}}, date(2026, 6, 12)) == date(
        2026, 6, 11
    )
    assert observation_date({"10Y": {date(2026, 6, 11)}}, date(2026, 6, 1)) is None


def test_yield_curves_are_dated_by_a_real_trading_day() -> None:
    # Regression: a weekend target date was shown as the curve date.
    curves = econ(FakeFred()).yield_curves().curves
    assert all(c.date.weekday() < 5 for c in curves)
    assert all(p.value is not None for c in curves for p in c.points)


def test_yield_curves_today_month_and_year_ago() -> None:
    curves = econ(FakeFred()).yield_curves()
    labels = [c.label for c in curves.curves]
    assert labels == ["Latest", "1 month ago", "1 year ago"]
    latest, _, year_ago = curves.curves
    assert [p.tenor for p in latest.points] == [t for t, _, _ in TENORS]
    assert latest.points[-1].value == pytest.approx(4.36)  # 30Y
    assert year_ago.points[-1].value == pytest.approx(4.86)  # 0.5 higher a year ago
