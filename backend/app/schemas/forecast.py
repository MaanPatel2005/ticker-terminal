"""Forecast responses (Phase 8)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class ValuePoint(BaseModel):
    date: date
    value: float


class ForecastPoint(BaseModel):
    date: date
    mean: float
    lower: float
    upper: float


class BacktestScore(BaseModel):
    mae: float | None
    rmse: float | None
    mape: float | None
    coverage: float | None
    skill: float | None
    origins: int


class ModelForecast(BaseModel):
    key: str
    name: str
    details: str
    forecast: list[ForecastPoint]
    backtest: BacktestScore


class DecompositionPoint(BaseModel):
    date: date
    trend: float
    seasonal: float
    remainder: float


class DecompositionOut(BaseModel):
    period: int
    trend_strength: float
    seasonal_strength: float
    points: list[DecompositionPoint]


class ForecastOut(BaseModel):
    kind: Literal["stock", "econ"]
    id: str
    title: str
    units: str
    frequency: str  # "Daily (trading days)", "Monthly", "Quarterly"
    step_label: str  # "trading day", "month", "quarter"
    horizon: int
    level: float
    history: list[ValuePoint]
    models: list[ModelForecast]
    best: str | None
    decomposition: DecompositionOut | None
    as_of: datetime
    source: str
