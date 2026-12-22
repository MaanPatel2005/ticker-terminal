"""Economic indicators and the Treasury yield curve from FRED."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from app.core.cache import TTLCache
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


class EconService:
    def __init__(
        self,
        providers: Sequence[EconProvider],
        cache: TTLCache | None = None,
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
        today = self._clock().date()
        start = date(today.year - years - (1 if spec.yoy else 0), 1, 1)
        points, source = self._fetch(spec.fred_id, start)
        if spec.yoy:
            points = year_over_year(points)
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

        latest_date = max(p[-1].date for p in by_tenor.values() if p)
        targets = [
            ("Latest", latest_date),
            ("1 month ago", latest_date - timedelta(days=30)),
            ("1 year ago", latest_date - timedelta(days=365)),
        ]
        curves = []
        for label, target in targets:
            points = []
            for tenor, _, months in TENORS:
                hit = value_on_or_before(by_tenor[tenor], target)
                points.append(
                    YieldPoint(tenor=tenor, months=months, value=hit.value if hit else None)
                )
            curves.append(YieldCurve(label=label, date=target, points=points))
        return YieldCurves(curves=curves, source=fetched[0][1])
