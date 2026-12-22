"""Economic indicators and the Treasury yield curve from FRED."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from app.core.cache import Cache, TTLCache
from app.providers.base import EconProvider, ProviderError
from app.schemas.overview import EconPoint, EconSeries, YieldCurve, YieldCurves, YieldPoint
from app.services.fallback import first_success

SIX_HOURS = 6 * 3600


@dataclass(frozen=True)
class SeriesDef:
    fred_id: str
    title: str
    units: str
    frequency: str
    yoy: bool = False  # convert an index level into a year-over-year percent change


SERIES: dict[str, SeriesDef] = {
    "fed_funds": SeriesDef("FEDFUNDS", "Fed funds rate", "%", "Monthly"),
    "cpi": SeriesDef("CPIAUCSL", "Inflation (CPI, year over year)", "%", "Monthly", yoy=True),
    "unemployment": SeriesDef("UNRATE", "Unemployment rate", "%", "Monthly"),
    "gdp": SeriesDef("A191RL1Q225SBEA", "Real GDP growth (annualized)", "%", "Quarterly"),
    "treasury_10y": SeriesDef("DGS10", "10-year Treasury yield", "%", "Daily"),
    "spread_10y2y": SeriesDef("T10Y2Y", "10-year minus 2-year spread", "pts", "Daily"),
}

TENORS: list[tuple[str, str, int]] = [
    ("1M", "DGS1MO", 1),
    ("3M", "DGS3MO", 3),
    ("6M", "DGS6MO", 6),
    ("1Y", "DGS1", 12),
    ("2Y", "DGS2", 24),
    ("5Y", "DGS5", 60),
    ("10Y", "DGS10", 120),
    ("30Y", "DGS30", 360),
]


def year_over_year(points: list[EconPoint]) -> list[EconPoint]:
    """Percent change vs the same month a year earlier (monthly data)."""
    by_month = {(p.date.year, p.date.month): p.value for p in points}
    out = []
    for p in points:
        base = by_month.get((p.date.year - 1, p.date.month))
        if base:
            out.append(EconPoint(date=p.date, value=round((p.value / base - 1) * 100, 2)))
    return out


def value_on_or_before(points: list[EconPoint], day: date) -> EconPoint | None:
    earlier = [p for p in points if p.date <= day]
    return earlier[-1] if earlier else None


def years_back(day: date, years: int) -> date:
    """The same calendar day `years` earlier; Feb 29 falls back to Feb 28."""
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def observation_date(dates_by_tenor: dict[str, set[date]], target: date) -> date | None:
    """The latest date on or before `target` with a yield for every tenor.

    Falls back to the 10-year series alone if no date has all tenors.
    """
    filled = [d for d in dates_by_tenor.values() if d]
    common = set.intersection(*filled) if filled else set()
    candidates = [d for d in common if d <= target] or [
        d for d in dates_by_tenor.get("10Y", set()) if d <= target
    ]
    return max(candidates) if candidates else None


class EconService:
    def __init__(
        self,
        providers: Sequence[EconProvider],
        cache: Cache | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._providers = providers
        self._cache = cache or TTLCache()
        self._clock = clock

    def _fetch(self, fred_id: str, start: date) -> tuple[list[EconPoint], str]:
        def call() -> tuple[list[EconPoint], str]:
            return first_success(self._providers, lambda p: (p.get_series(fred_id, start), p.name))

        result, _ = self._cache.get_or_fetch(
            ("fred", fred_id, start.isoformat()), SIX_HOURS, call, fallback_on=(ProviderError,)
        )
        return result

    def series(self, key: str, years: int = 10) -> EconSeries:
        spec = SERIES[key]
        display_start = years_back(self._clock().date(), years)
        # Year-over-year values need the 12 months before the window, too.
        fetch_start = years_back(display_start, 1) if spec.yoy else display_start
        points, source = self._fetch(spec.fred_id, fetch_start.replace(day=1))
        if spec.yoy:
            points = year_over_year(points)
        points = [p for p in points if p.date >= display_start]
        return EconSeries(
            id=key,
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            points=points,
            latest=points[-1] if points else None,
            previous=points[-2] if len(points) > 1 else None,
            source=source,
        )

    def overview(self) -> list[EconSeries]:
        """Every indicator with just its latest points (the page fetches full history on demand)."""

        def one(key: str) -> EconSeries | None:
            try:
                full = self.series(key, years=2)
            except ProviderError:
                return None
            return full.model_copy(update={"points": full.points[-24:]})

        with ThreadPoolExecutor(max_workers=len(SERIES)) as pool:
            results = list(pool.map(one, SERIES))
        series = [s for s in results if s is not None]
        if not series:
            raise ProviderError("no economic series available")
        return series

    def yield_curves(self) -> YieldCurves:
        today = self._clock().date()
        start = today - timedelta(days=400)
        with ThreadPoolExecutor(max_workers=len(TENORS)) as pool:
            fetched = list(pool.map(lambda t: self._fetch(t[1], start), TENORS))
        by_tenor = {tenor[0]: points for tenor, (points, _) in zip(TENORS, fetched, strict=True)}

        values = {t: {p.date: p.value for p in pts} for t, pts in by_tenor.items()}
        dates = {t: set(v) for t, v in values.items()}
        latest = observation_date(dates, date.max)
        if latest is None:
            raise ProviderError("no Treasury yields available")
        targets = [
            ("Latest", latest),
            ("1 month ago", latest - timedelta(days=30)),
            ("1 year ago", latest - timedelta(days=365)),
        ]
        curves = []
        for label, target in targets:
            # Use one real trading day per curve, and date the curve by it.
            day = observation_date(dates, target)
            if day is None:
                continue
            points = [
                YieldPoint(tenor=tenor, months=months, value=values[tenor].get(day))
                for tenor, _, months in TENORS
            ]
            curves.append(YieldCurve(label=label, date=day, points=points))
        return YieldCurves(curves=curves, source=fetched[0][1])
