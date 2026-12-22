"""Market overview and economic data endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_econ_service, get_market_overview_service
from app.schemas.market import Quote
from app.schemas.overview import (
    EconSeries,
    MarketSnapshot,
    MarketStatus,
    SectorPerformance,
    YieldCurves,
)
from app.services.econ import SERIES, EconService
from app.services.market_overview import MarketOverviewService

router = APIRouter(tags=["market overview"])
Overview = Annotated[MarketOverviewService, Depends(get_market_overview_service)]
Econ = Annotated[EconService, Depends(get_econ_service)]


@router.get("/market/status")
def get_status(service: Overview) -> MarketStatus:
    return service.status()


@router.get("/market/indices")
def get_indices(service: Overview) -> list[Quote]:
    return service.indices()


@router.get("/market/sectors")
def get_sectors(service: Overview) -> list[SectorPerformance]:
    return service.sectors()


@router.get("/market/snapshot")
def get_snapshot(service: Overview) -> MarketSnapshot:
    """S&P 500 movers, breadth, and heat map data. The first call can take ~15 s."""
    return service.snapshot()


@router.get("/econ/overview")
def get_econ_overview(service: Econ) -> list[EconSeries]:
    return service.overview()


@router.get("/econ/series/{key}")
def get_econ_series(
    key: str, service: Econ, years: Annotated[int, Query(ge=1, le=50)] = 10
) -> EconSeries:
    if key not in SERIES:
        raise HTTPException(404, f"Unknown series. Use one of: {', '.join(SERIES)}")
    return service.series(key, years)


@router.get("/econ/yield-curve")
def get_yield_curve(service: Econ) -> YieldCurves:
    return service.yield_curves()
