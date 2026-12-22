"""FastAPI application entry point.

Run locally with:  uvicorn app.main:app --reload
Interactive docs:  http://localhost:8000/docs
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routers import company, health, market, overview
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.providers.base import ProviderError
from app.services.company import NotApplicable
from app.services.market_data import SymbolNotFound


async def _symbol_not_found(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": f"Unknown symbol: {exc}"})


async def _not_applicable(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


async def _provider_error(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "Market data is temporarily unavailable. Try again shortly."},
    )


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version=settings.version)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(SymbolNotFound, _symbol_not_found)
    app.add_exception_handler(NotApplicable, _not_applicable)
    app.add_exception_handler(ProviderError, _provider_error)
    app.include_router(health.router, prefix="/api")
    app.include_router(market.router, prefix="/api")
    app.include_router(company.router, prefix="/api")
    app.include_router(overview.router, prefix="/api")
    return app


app = create_app()
