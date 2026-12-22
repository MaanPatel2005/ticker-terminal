"""Forecasts for stocks and economic series: data, dates and caching (Phase 8).

The math lives in forecast.py. This module turns prices and FRED series into
evenly spaced arrays, runs the models, and puts real dates back on the result:
future trading sessions from the NYSE calendar for stocks, month or quarter
ends for economic data.

Stock prices are modelled as log prices: a 10% move counts the same at $20 as
at $500, and the back-transformed intervals can never go below zero.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pandas as pd

from app.core.cache import Cache, TTLCache
from app.schemas.forecast import (
    BacktestScore,
    DecompositionOut,
    DecompositionPoint,
    ForecastOut,
    ForecastPoint,
    ModelForecast,
    ValuePoint,
)
from app.services import forecast as fc
from app.services.econ import SERIES, EconService
from app.services.market_data import MarketDataService
from app.services.market_hours import last_closed_session, session_opens
from app.services.ranges import market_date

CACHE_SECONDS = 3600


class BadHorizon(ValueError):
    """The horizon is out of range, or there is too little history to forecast."""


@dataclass(frozen=True)
class Frequency:
    label: str
    step: str
    max_horizon: int
    min_train: int
    season: int | None  # cycle length for decomposition, in steps


STOCK = Frequency("Daily (trading days)", "trading day", 63, 60, None)
MONTHLY = Frequency("Monthly", "month", 24, 36, 12)
QUARTERLY = Frequency("Quarterly", "quarter", 8, 16, 4)


def add_months(day: date, months: int) -> date:
    """The first day of the month `months` after `day`'s month."""
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def future_sessions(after: date, count: int) -> list[date]:
    """The next `count` NYSE trading days after `after`."""
    opens = session_opens(after + timedelta(days=1), after + timedelta(days=count * 2 + 14))
    return [market_date(t) for t in opens][:count]


def to_regular(points: list[ValuePoint], frequency: str) -> tuple[list[ValuePoint], Frequency]:
    """Economic data at an even spacing. Daily series (Treasury yields) become
    monthly averages; FRED dates monthly and quarterly values on the period's first day."""
    if frequency == "Quarterly":
        return points, QUARTERLY
    if frequency == "Monthly":
        return points, MONTHLY
    frame = pd.Series([p.value for p in points], index=pd.to_datetime([p.date for p in points]))
    monthly = frame.resample("MS").mean().dropna()
    return [ValuePoint(date=d.date(), value=float(v)) for d, v in monthly.items()], MONTHLY


class ForecastService:
    def __init__(
        self,
        market: MarketDataService,
        econ: EconService,
        cache: Cache | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._market = market
        self._econ = econ
        self._cache = cache or TTLCache(max_entries=128)
        self._clock = clock

    # ---- stocks ---------------------------------------------------------
    def stock(self, symbol: str, horizon: int) -> ForecastOut:
        self._check(horizon, STOCK)
        history = self._market.history(symbol, "1Y", [])
        # Only settled sessions: today's bar is still moving during trading hours.
        settled = last_closed_session(self._clock())
        last_day = market_date(settled.open) if settled else None
        points = [
            ValuePoint(date=market_date(b.time), value=b.close)
            for b in history.bars
            if last_day is None or market_date(b.time) <= last_day
        ]
        if len(points) < STOCK.min_train:
            raise BadHorizon(f"Not enough price history to forecast {history.symbol} yet")
        key = ("stock", history.symbol, horizon, points[-1].date)

        def build() -> ForecastOut:
            return self._build(
                kind="stock",
                id_=history.symbol,
                title=history.symbol,
                units="$",
                points=points,
                freq=STOCK,
                horizon=horizon,
                future=future_sessions(points[-1].date, horizon),
                log=True,
                source=history.source,
            )

        return self._cache.get_or_fetch(key, CACHE_SECONDS, build, fallback_on=())[0]

    # ---- economic series ------------------------------------------------
    def econ(self, key: str, horizon: int) -> ForecastOut:
        spec = SERIES[key]
        raw = self._econ.series(key, years=15)
        points, freq = to_regular(
            [ValuePoint(date=p.date, value=p.value) for p in raw.points], raw.frequency
        )
        self._check(horizon, freq)
        if len(points) < freq.min_train:
            raise BadHorizon(f"Not enough history to forecast {spec.title} yet")
        months = 3 if freq is QUARTERLY else 1
        last = points[-1].date
        future = [add_months(last, months * (i + 1)) for i in range(horizon)]
        cache_key = ("econ", key, horizon, last)

        def build() -> ForecastOut:
            return self._build(
                kind="econ",
                id_=key,
                title=spec.title,
                units=spec.units,
                points=points,
                freq=freq,
                horizon=horizon,
                future=future,
                log=False,
                source=raw.source,
            )

        return self._cache.get_or_fetch(cache_key, CACHE_SECONDS, build, fallback_on=())[0]

    # ---- shared -----------------------------------------------------------
    @staticmethod
    def _check(horizon: int, freq: Frequency) -> None:
        if not 1 <= horizon <= freq.max_horizon:
            raise BadHorizon(
                f"Horizon must be between 1 and {freq.max_horizon} {freq.step}s for this series"
            )

    def _build(
        self,
        *,
        kind: str,
        id_: str,
        title: str,
        units: str,
        points: list[ValuePoint],
        freq: Frequency,
        horizon: int,
        future: list[date],
        log: bool,
        source: str,
    ) -> ForecastOut:
        values = np.array([p.value for p in points], dtype=float)
        y = np.log(values) if log else values
        run = fc.run_models(y, horizon, freq.min_train, transform=np.exp if log else None)

        models = [
            ModelForecast(
                key=r.model.key,
                name=r.model.name,
                details=r.forecast.details,
                forecast=[
                    ForecastPoint(date=d, mean=_round(m), lower=_round(lo), upper=_round(hi))
                    for d, m, lo, hi in zip(
                        future, r.forecast.mean, r.forecast.lower, r.forecast.upper, strict=True
                    )
                ],
                backtest=BacktestScore(
                    mae=r.backtest.mae,
                    rmse=r.backtest.rmse,
                    mape=r.backtest.mape,
                    coverage=r.backtest.coverage,
                    skill=r.backtest.skill,
                    origins=r.backtest.origins,
                ),
            )
            for r in run.results
        ]

        decomposition = None
        if freq.season and (d := fc.decompose(values, freq.season)) is not None:
            decomposition = DecompositionOut(
                period=d.period,
                trend_strength=round(d.trend_strength, 3),
                seasonal_strength=round(d.seasonal_strength, 3),
                points=[
                    DecompositionPoint(
                        date=p.date,
                        trend=_round(t),
                        seasonal=_round(s),
                        remainder=_round(r),
                    )
                    for p, t, s, r in zip(points, d.trend, d.seasonal, d.remainder, strict=True)
                ],
            )

        return ForecastOut(
            kind=kind,  # type: ignore[arg-type]
            id=id_,
            title=title,
            units=units,
            frequency=freq.label,
            step_label=freq.step,
            horizon=horizon,
            level=fc.LEVEL,
            history=points,
            models=models,
            best=run.best,
            decomposition=decomposition,
            as_of=self._clock(),
            source=source,
        )


def _round(value: float) -> float:
    return round(float(value), 4)
