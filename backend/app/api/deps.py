"""Shared objects injected into route handlers (FastAPI dependencies).

Tests replace these with fakes via app.dependency_overrides.
"""

from functools import lru_cache
from pathlib import Path

from app.core.cache import TTLCache
from app.core.config import get_settings
from app.providers.base import MarketDataProvider
from app.providers.finnhub_provider import FinnhubProvider
from app.providers.yfinance_provider import YFinanceProvider
from app.services.market_data import MarketDataService
from app.services.symbols import SymbolDirectory

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@lru_cache
def get_symbol_directory() -> SymbolDirectory:
    return SymbolDirectory.from_csv(DATA_DIR / "symbols.csv")


@lru_cache
def get_market_data_service() -> MarketDataService:
    settings = get_settings()
    providers: list[MarketDataProvider] = [YFinanceProvider()]
    if settings.finnhub_api_key:
        providers.append(FinnhubProvider(settings.finnhub_api_key))
    return MarketDataService(providers, get_symbol_directory(), TTLCache())
