"""Forecasting models, backtests and decomposition (Phase 8).

Everything here works on plain arrays of numbers, oldest first, with no dates
and no I/O, so each piece can be tested against hand-worked examples. The
service in forecast_service.py fetches the data and attaches dates.

Models, from simplest to most flexible:
- naive: tomorrow equals today. The benchmark every other model must beat.
- drift: a straight line from the first to the last value, extended.
- ets: exponential smoothing with a damped trend (Holt's method): recent values
  count more, and the trend fades out instead of running forever.
- arima: ARIMA(p,1,q) with drift; p and q (0-2 each) are picked by AIC on the
  training data only.

Backtests use a rolling origin: pretend it is an earlier date, fit on what was
known then, forecast, and score against what actually happened. Repeating this
at several origins gives an honest error estimate.
"""

import math
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from statistics import NormalDist

import numpy as np
import pandas as pd

LEVEL = 0.80  # prediction intervals cover 80% of outcomes if the model is right
MAX_ORIGINS = 5


@dataclass
class Forecast:
    mean: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    details: str = ""


@dataclass
class Backtest:
    mae: float | None
    rmse: float | None
    mape: float | None  # percent; None when an actual value is zero
    coverage: float | None  # share of actuals inside the interval
    skill: float | None = None  # 1 - MAE / naive MAE; positive beats naive
    origins: int = 0


@dataclass
class Model:
    key: str
    name: str
    fit: Callable[[np.ndarray, int, float], Forecast]
    min_points: int = 10


def _z(level: float) -> float:
    return NormalDist().inv_cdf(0.5 + level / 2)


def naive(y: np.ndarray, horizon: int, level: float = LEVEL) -> Forecast:
    """Last value carried forward. Interval widens with the square root of the step,
    as for a random walk."""
    steps = np.arange(1, horizon + 1)
    sigma = float(np.std(np.diff(y), ddof=1)) if len(y) > 2 else 0.0
    mean = np.full(horizon, y[-1], dtype=float)
    width = _z(level) * sigma * np.sqrt(steps)
    return Forecast(mean, mean - width, mean + width, "last value")


def drift(y: np.ndarray, horizon: int, level: float = LEVEL) -> Forecast:
    """Random walk with drift: the average step so far, repeated."""
    n = len(y)
    steps = np.arange(1, horizon + 1)
    slope = (y[-1] - y[0]) / (n - 1)
    residuals = np.diff(y) - slope
    sigma = float(np.std(residuals, ddof=1)) if n > 2 else 0.0
    mean = y[-1] + steps * slope
    # The slope itself is estimated, which adds the k/(n-1) term.
    width = _z(level) * sigma * np.sqrt(steps * (1 + steps / (n - 1)))
    return Forecast(mean, mean - width, mean + width, f"{slope:+.4g} per step")


def ets(y: np.ndarray, horizon: int, level: float = LEVEL) -> Forecast:
    from statsmodels.tsa.exponential_smoothing.ets import ETSModel

    series = pd.Series(y, dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = ETSModel(series, error="add", trend="add", damped_trend=True).fit(disp=False)
        frame = result.get_prediction(start=len(y), end=len(y) + horizon - 1).summary_frame(
            alpha=1 - level
        )
    # params is positional here; pair it with the names.
    params = dict(zip(result.param_names, np.asarray(result.params), strict=True))
    details = "level weight {:.2f}, trend weight {:.2f}, damping {:.2f}".format(
        params["smoothing_level"], params["smoothing_trend"], params["damping_trend"]
    )
    return Forecast(
        frame["mean"].to_numpy(),
        frame["pi_lower"].to_numpy(),
        frame["pi_upper"].to_numpy(),
        details,
    )


def arima(y: np.ndarray, horizon: int, level: float = LEVEL) -> Forecast:
    from statsmodels.tsa.arima.model import ARIMA

    best = None
    best_order = (0, 1, 0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for p in range(3):
            for q in range(3):
                try:
                    fitted = ARIMA(y, order=(p, 1, q), trend="t").fit()
                except Exception:  # noqa: BLE001 - some orders fail to converge; skip them
                    continue
                if best is None or fitted.aic < best.aic:
                    best, best_order = fitted, (p, 1, q)
        if best is None:  # pragma: no cover - the (0,1,0) model always fits
            return drift(y, horizon, level)
        prediction = best.get_forecast(horizon)
        bounds = np.asarray(prediction.conf_int(alpha=1 - level))
    p, d, q = best_order
    return Forecast(
        np.asarray(prediction.predicted_mean),
        bounds[:, 0],
        bounds[:, 1],
        f"ARIMA({p},{d},{q}) with drift, picked by AIC",
    )


MODELS: list[Model] = [
    Model("naive", "Naive", naive, min_points=3),
    Model("drift", "Drift", drift, min_points=3),
    Model("ets", "Exponential smoothing", ets, min_points=20),
    Model("arima", "ARIMA", arima, min_points=30),
]


def score(actual: np.ndarray, forecast: Forecast) -> dict[str, float | None]:
    """Error metrics of one forecast against what happened (same length)."""
    errors = actual - forecast.mean
    mape = None if np.any(actual == 0) else float(np.mean(np.abs(errors / actual)) * 100)
    inside = (actual >= forecast.lower) & (actual <= forecast.upper)
    return {
        "mae": float(np.mean(np.abs(errors))),
        "rmse": float(math.sqrt(np.mean(errors**2))),
        "mape": mape,
        "coverage": float(np.mean(inside)),
    }


def backtest_origins(n: int, horizon: int, min_train: int) -> list[int]:
    """Training lengths for a rolling-origin backtest, newest first: each forecast
    covers `horizon` steps that the model never saw."""
    origins: list[int] = []
    end = n - horizon
    while end >= min_train and len(origins) < MAX_ORIGINS:
        origins.append(end)
        end -= horizon
    return origins


def backtest(
    y: np.ndarray,
    horizon: int,
    model: Model,
    min_train: int,
    *,
    transform: Callable[[np.ndarray], np.ndarray] | None = None,
    level: float = LEVEL,
) -> Backtest:
    """Average errors over rolling origins. With `transform`, models work on y
    (e.g. log prices) and errors are measured after transforming back."""
    back = transform or (lambda a: a)
    results = []
    for train in backtest_origins(len(y), horizon, max(min_train, model.min_points)):
        f = model.fit(y[:train], horizon, level)
        actual = back(y[train : train + horizon])
        results.append(score(actual, Forecast(back(f.mean), back(f.lower), back(f.upper))))
    if not results:
        return Backtest(None, None, None, None)

    def avg(key: str) -> float | None:
        values = [r[key] for r in results]
        return None if any(v is None for v in values) else float(np.mean(values))  # type: ignore[arg-type]

    return Backtest(avg("mae"), avg("rmse"), avg("mape"), avg("coverage"), origins=len(results))


@dataclass
class ModelResult:
    model: Model
    forecast: Forecast
    backtest: Backtest


@dataclass
class Run:
    results: list[ModelResult] = field(default_factory=list)

    @property
    def best(self) -> str | None:
        """The model with the lowest backtest MAE (naive wins ties)."""
        scored = [r for r in self.results if r.backtest.mae is not None]
        if not scored:
            return None
        return min(scored, key=lambda r: r.backtest.mae or 0).model.key


def run_models(
    y: np.ndarray,
    horizon: int,
    min_train: int,
    *,
    transform: Callable[[np.ndarray], np.ndarray] | None = None,
    level: float = LEVEL,
) -> Run:
    """Fit every model that has enough data, forecast `horizon` steps, and backtest it."""
    back = transform or (lambda a: a)
    run = Run()
    for model in MODELS:
        if len(y) < model.min_points:
            continue
        f = model.fit(y, horizon, level)
        run.results.append(
            ModelResult(
                model,
                Forecast(back(f.mean), back(f.lower), back(f.upper), f.details),
                backtest(y, horizon, model, min_train, transform=transform, level=level),
            )
        )
    naive_mae = next((r.backtest.mae for r in run.results if r.model.key == "naive"), None)
    for r in run.results:
        if naive_mae and r.backtest.mae is not None:
            r.backtest.skill = 1 - r.backtest.mae / naive_mae
    return run


@dataclass
class Decomposition:
    period: int
    trend: np.ndarray
    seasonal: np.ndarray
    remainder: np.ndarray
    trend_strength: float
    seasonal_strength: float


def strength(component: np.ndarray, remainder: np.ndarray) -> float:
    """How much of the variation a component explains beyond noise, from 0 to 1
    (Wang, Smith and Hyndman's measure)."""
    total = np.var(component + remainder)
    if total == 0:
        return 0.0
    return float(max(0.0, 1 - np.var(remainder) / total))


def decompose(y: np.ndarray, period: int) -> Decomposition | None:
    """Split a series into trend + seasonal + remainder with STL. Needs two full cycles."""
    if len(y) < 2 * period + 1:
        return None
    from statsmodels.tsa.seasonal import STL

    result = STL(pd.Series(y, dtype=float), period=period, robust=True).fit()
    trend = np.asarray(result.trend)
    seasonal = np.asarray(result.seasonal)
    remainder = np.asarray(result.resid)
    return Decomposition(
        period,
        trend,
        seasonal,
        remainder,
        strength(trend, remainder),
        strength(seasonal, remainder),
    )
