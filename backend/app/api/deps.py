"""Shared objects injected into route handlers (FastAPI dependencies).

Optional sources switch on when configured in backend/.env:
- FINNHUB_API_KEY: news (primary), quote and profile fallback
- SEC_USER_AGENT: official SEC EDGAR financial statements (primary)
- FRED_API_KEY: official FRED API (the public CSV download is used otherwise)
Tests replace these with fakes via app.dependency_overrides.
"""

from functools import lru_cache
from pathlib import Path

from app.api.live import LiveHub
from app.core.cache import make_cache
from app.core.config import get_settings
from app.core.events import get_event_bus
from app.core.locks import ProcessLock
from app.db.session import get_engine, get_session_factory
from app.providers.base import (
    EconProvider,
    FinancialsProvider,
    MarketDataProvider,
    NewsProvider,
    ProfileProvider,
)
from app.providers.fake_provider import FakeDataProvider, FakeEconProvider
from app.providers.finnhub_provider import FinnhubProvider
from app.providers.fred_provider import FredApiProvider, FredCsvProvider
from app.providers.sec_edgar_provider import SecEdgarProvider
from app.providers.yfinance_provider import YFinanceProvider
from app.services.alerts import AlertService
from app.services.company import CompanyService
from app.services.econ import EconService
from app.services.forecast_service import ForecastService
from app.services.market_data import MarketDataService
from app.services.market_overview import MarketOverviewService
from app.services.news import NewsService
from app.services.performance import PerformanceService
from app.services.screener import ScreenerService
from app.services.symbols import SymbolDirectory
from app.services.trading import TradingService
from app.services.watchlists import WatchlistService

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@lru_cache
def get_symbol_directory() -> SymbolDirectory:
    return SymbolDirectory.from_csv(DATA_DIR / "symbols.csv")


@lru_cache
def _fake() -> bool:
    return get_settings().data_provider == "fake"


@lru_cache
def _yfinance() -> YFinanceProvider | FakeDataProvider:
    """The primary data source; replaced by made-up data when DATA_PROVIDER=fake."""
    if _fake():
        return FakeDataProvider()
    return YFinanceProvider()


@lru_cache
def _finnhub() -> FinnhubProvider | None:
    if _fake():
        return None
    key = get_settings().finnhub_api_key
    return FinnhubProvider(key) if key else None


@lru_cache
def get_market_data_service() -> MarketDataService:
    providers: list[MarketDataProvider] = [_yfinance()]
    if finnhub := _finnhub():
        providers.append(finnhub)
    return MarketDataService(providers, get_symbol_directory(), make_cache("market"))


@lru_cache
def get_company_service() -> CompanyService:
    profiles: list[ProfileProvider] = [_yfinance()]
    financials: list[FinancialsProvider] = []
    if finnhub := _finnhub():
        profiles.append(finnhub)
    if (agent := get_settings().sec_user_agent) and not _fake():
        financials.append(SecEdgarProvider(agent))
    financials.append(_yfinance())
    # Statements and profiles are larger, so they get their own small cache.
    return CompanyService(
        profiles, financials, get_symbol_directory(), make_cache("company", max_entries=256)
    )


@lru_cache
def get_news_service() -> NewsService:
    providers: list[NewsProvider] = []
    if finnhub := _finnhub():
        providers.append(finnhub)
    providers.append(_yfinance())
    return NewsService(providers, get_symbol_directory(), make_cache("news", max_entries=256))


@lru_cache
def get_market_overview_service() -> MarketOverviewService:
    return MarketOverviewService(
        [_yfinance()], get_symbol_directory(), make_cache("overview", max_entries=64)
    )


@lru_cache
def get_econ_service() -> EconService:
    if _fake():
        return EconService([FakeEconProvider()], make_cache("econ", max_entries=128))
    providers: list[EconProvider] = []
    if key := get_settings().fred_api_key:
        providers.append(FredApiProvider(key))
    providers.append(FredCsvProvider())
    return EconService(providers, make_cache("econ", max_entries=128))


@lru_cache
def get_trading_service() -> TradingService:
    # On Postgres the trading lock is shared by the API and worker processes.
    return TradingService(
        get_market_data_service(), lock=ProcessLock(get_engine()), events=get_event_bus()
    )


@lru_cache
def get_watchlist_service() -> WatchlistService:
    return WatchlistService(get_symbol_directory())


@lru_cache
def get_performance_service() -> PerformanceService:
    return PerformanceService(get_trading_service(), get_market_data_service())


@lru_cache
def get_screener_service() -> ScreenerService:
    return ScreenerService([_yfinance()], get_symbol_directory(), get_session_factory())


@lru_cache
def get_alert_service() -> AlertService:
    return AlertService(get_market_data_service(), events=get_event_bus())


@lru_cache
def get_live_hub() -> LiveHub:
    return LiveHub(
        get_market_data_service(),
        get_symbol_directory(),
        get_event_bus(),
        allowed_origins=get_settings().cors_origins,
    )


@lru_cache
def get_forecast_service() -> ForecastService:
    return ForecastService(
        get_market_data_service(),
        get_econ_service(),
        make_cache("forecast", max_entries=128),
    )
