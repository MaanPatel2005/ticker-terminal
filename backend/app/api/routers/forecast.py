"""Forecasts for stocks and economic series (Phase 8)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_forecast_service
from app.schemas.forecast import ForecastOut
from app.services.econ import SERIES
from app.services.forecast_service import ForecastService

router = APIRouter(tags=["forecasting"])
Forecasts = Annotated[ForecastService, Depends(get_forecast_service)]


@router.get("/forecast/stock/{symbol}")
def stock_forecast(
    symbol: str, service: Forecasts, horizon: Annotated[int, Query(ge=1, le=63)] = 21
) -> ForecastOut:
    """Forecast the closing price `horizon` trading days ahead with every model,
    plus each model's backtest score."""
    return service.stock(symbol, horizon)


@router.get("/forecast/econ/{key}")
def econ_forecast(
    key: str, service: Forecasts, horizon: Annotated[int, Query(ge=1, le=24)] = 12
) -> ForecastOut:
    """Forecast an economic series `horizon` months (or quarters) ahead, with a
    trend and seasonality breakdown."""
    if key not in SERIES:
        raise HTTPException(status_code=404, detail=f"Unknown series: {key}")
    return service.econ(key, horizon)
