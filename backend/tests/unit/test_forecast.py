"""Forecast models, metrics, backtests and decomposition (Phase 8)."""

from datetime import date

import numpy as np
import pytest

from app.services import forecast as fc
from app.services.forecast import Forecast, Model


def walk(n: int = 300, drift: float = 0.0, seed: int = 0) -> np.ndarray:
    return np.cumsum(np.random.default_rng(seed).normal(drift, 1.0, n)) + 100


# ------------------------------------------------------------ the models
def test_naive_repeats_the_last_value_with_a_widening_band() -> None:
    f = fc.naive(np.array([1.0, 2.0, 4.0]), 2)
    assert list(f.mean) == [4.0, 4.0]
    # Steps are 1 and 2: sample std 0.7071; z(80%) = 1.2816.
    assert f.upper[0] - 4 == pytest.approx(1.2816 * 0.70711, abs=1e-3)
    assert f.upper[1] - 4 == pytest.approx((f.upper[0] - 4) * np.sqrt(2))
    assert f.lower[0] == pytest.approx(8 - f.upper[0])


def test_drift_extends_the_line_from_first_to_last() -> None:
    f = fc.drift(np.array([0.0, 1.0, 2.0, 3.0, 4.0]), 2)
    assert list(f.mean) == [5.0, 6.0]
    # Perfectly steady steps: no uncertainty left.
    assert list(f.lower) == list(f.mean) == list(f.upper)
    assert "+1 per step" in f.details


def test_ets_follows_a_trend_and_brackets_its_forecast() -> None:
    y = np.arange(80, dtype=float) * 0.5 + np.random.default_rng(1).normal(0, 0.2, 80)
    f = fc.ets(y, 6)
    assert f.mean[0] > y[-5]  # keeps going up
    assert np.all(f.lower < f.mean) and np.all(f.mean < f.upper)
    assert "damping" in f.details


def test_arima_picks_an_order_and_brackets_its_forecast() -> None:
    f = fc.arima(walk(150, drift=0.3), 5)
    assert f.details.startswith("ARIMA(") and "AIC" in f.details
    assert np.all(f.lower < f.mean) and np.all(f.mean < f.upper)
    assert np.all(np.diff(f.upper - f.lower) > 0)  # further out, less certain


# ------------------------------------------------------------ scoring
def test_score_matches_a_hand_worked_example() -> None:
    forecast = Forecast(np.array([12.0, 18.0]), np.array([11.0, 15.0]), np.array([13.0, 25.0]))
    s = fc.score(np.array([10.0, 20.0]), forecast)
    assert s["mae"] == 2.0
    assert s["rmse"] == 2.0
    assert s["mape"] == pytest.approx(15.0)  # (20% + 10%) / 2
    assert s["coverage"] == 0.5  # 10 is outside [11, 13]; 20 is inside [15, 25]


def test_mape_is_undefined_when_an_actual_is_zero() -> None:
    forecast = Forecast(np.array([1.0]), np.array([0.0]), np.array([2.0]))
    assert fc.score(np.array([0.0]), forecast)["mape"] is None


def test_backtest_origins_step_back_one_horizon_at_a_time() -> None:
    assert fc.backtest_origins(100, 10, 60) == [90, 80, 70, 60]
    assert len(fc.backtest_origins(1000, 5, 60)) == fc.MAX_ORIGINS
    assert fc.backtest_origins(50, 10, 60) == []


def test_backtests_never_show_a_model_the_future() -> None:
    y = np.arange(100, dtype=float)
    seen: list[int] = []

    def spy(train: np.ndarray, horizon: int, level: float) -> Forecast:
        seen.append(len(train))
        assert train[-1] == len(train) - 1  # nothing after the origin
        return fc.naive(train, horizon, level)

    result = fc.backtest(y, 10, Model("spy", "Spy", spy), min_train=60)
    assert seen == [90, 80, 70, 60]
    assert result.origins == 4
    # A naive forecast on a straight line is off by 1, 2, ..., 10: mean 5.5.
    assert result.mae == pytest.approx(5.5)


def test_backtest_with_too_little_data_has_no_scores() -> None:
    result = fc.backtest(np.arange(20.0), 10, fc.MODELS[0], min_train=60)
    assert result.mae is None and result.origins == 0


# ------------------------------------------------------------ running every model
def test_drift_beats_naive_on_a_steady_trend() -> None:
    run = fc.run_models(walk(300, drift=2.0, seed=3), 10, 60)
    by_key = {r.model.key: r for r in run.results}
    assert set(by_key) == {"naive", "drift", "ets", "arima"}
    assert by_key["naive"].backtest.skill == 0
    assert (by_key["drift"].backtest.skill or 0) > 0.3
    assert run.best != "naive"


def test_log_models_give_positive_prices_and_score_in_dollars() -> None:
    prices = np.exp(np.log(50) + np.cumsum(np.random.default_rng(5).normal(0, 0.02, 200)))
    run = fc.run_models(np.log(prices), 21, 60, transform=np.exp)
    for r in run.results:
        assert np.all(r.forecast.lower > 0)
        assert r.forecast.mean[0] == pytest.approx(prices[-1], rel=0.1)
        assert r.backtest.mae is not None and r.backtest.mae < 20  # dollars, not log units


def test_models_without_enough_data_are_left_out() -> None:
    run = fc.run_models(np.arange(25.0), 2, 10)
    assert [r.model.key for r in run.results] == ["naive", "drift", "ets"]


def test_best_prefers_naive_on_a_tie() -> None:
    run = fc.run_models(np.full(40, 5.0), 3, 20)
    assert run.best == "naive"


# ------------------------------------------------------------ decomposition
def test_decomposition_finds_a_seasonal_pattern() -> None:
    months = np.arange(72)
    y = 0.1 * months + 3 * np.sin(2 * np.pi * months / 12)
    d = fc.decompose(y, 12)
    assert d is not None
    assert d.seasonal_strength > 0.9 and d.trend_strength > 0.9
    assert np.allclose(d.trend + d.seasonal + d.remainder, y)


def test_decomposition_needs_two_full_cycles() -> None:
    assert fc.decompose(np.arange(20.0), 12) is None


def test_strength_of_a_flat_series_is_zero() -> None:
    assert fc.strength(np.zeros(5), np.zeros(5)) == 0.0


# ------------------------------------------------------------ dates
def test_future_dates() -> None:
    from app.services.forecast_service import add_months, future_sessions

    assert add_months(date(2026, 11, 1), 3) == date(2027, 2, 1)
    # Christmas Day 2026 is a Friday holiday, then a weekend.
    assert future_sessions(date(2026, 12, 24), 2) == [date(2026, 12, 28), date(2026, 12, 29)]
