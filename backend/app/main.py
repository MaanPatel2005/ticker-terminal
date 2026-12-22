"""FastAPI application entry point.

Run locally with:  uvicorn app.main:app --reload
Interactive docs:  http://localhost:8000/docs
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import (
    get_alert_service,
    get_performance_service,
    get_screener_service,
    get_trading_service,
)
from app.api.routers import alerts, company, health, market, overview, screener, trading
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import get_session_factory, run_migrations, seed
from app.jobs.scheduler import start_scheduler
from app.providers.base import ProviderError
from app.services.company import NotApplicable
from app.services.market_data import SymbolNotFound
from app.services.trading import NotFound, OrderRejected


async def _symbol_not_found(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": f"Unknown symbol: {exc}"})


async def _not_applicable(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


async def _not_found(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


async def _order_rejected(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Startup: migrate and seed the database, then start background jobs."""
    settings = get_settings()
    run_migrations(settings.database_url)
    with get_session_factory()() as db:
        seed(db)
    scheduler = (
        start_scheduler(
            get_session_factory(),
            get_trading_service,
            get_performance_service,
            get_screener_service,
            get_alert_service,
        )
        if settings.enable_jobs
        else None
    )
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


async def _provider_error(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "Market data is temporarily unavailable. Try again shortly."},
    )


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(SymbolNotFound, _symbol_not_found)
    app.add_exception_handler(NotApplicable, _not_applicable)
    app.add_exception_handler(ProviderError, _provider_error)
    app.add_exception_handler(NotFound, _not_found)
    app.add_exception_handler(OrderRejected, _order_rejected)
    app.include_router(health.router, prefix="/api")
    app.include_router(market.router, prefix="/api")
    app.include_router(company.router, prefix="/api")
    app.include_router(overview.router, prefix="/api")
    app.include_router(trading.router, prefix="/api")
    app.include_router(screener.router, prefix="/api")
    app.include_router(alerts.router, prefix="/api")
    return app


app = create_app()
