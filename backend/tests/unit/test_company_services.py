import pytest

from app.core.cache import TTLCache
from app.providers.base import ProviderError
from app.services.company import CompanyService, NotApplicable
from app.services.fallback import first_success
from app.services.market_data import SymbolNotFound
from app.services.news import NewsService
from tests.fakes import FakeCompanyProvider, directory


def companies(*providers: FakeCompanyProvider) -> CompanyService:
    return CompanyService(list(providers), list(providers), directory(), TTLCache())


def test_profile_falls_back_and_is_cached() -> None:
    down, backup = FakeCompanyProvider("down", fail=True), FakeCompanyProvider("backup")
    service = companies(down, backup)

    assert service.profile("aapl").source == "backup"
    service.profile("AAPL")
    assert backup.calls == [("profile", "AAPL")]


def test_financials_for_an_etf_are_not_applicable() -> None:
    provider = FakeCompanyProvider()
    with pytest.raises(NotApplicable, match="ETF"):
        companies(provider).financials("SPY", "income", "annual")
    assert provider.calls == []


def test_financials_cached_per_statement_and_period() -> None:
    provider = FakeCompanyProvider()
    service = companies(provider)
    service.financials("AAPL", "income", "annual")
    service.financials("AAPL", "income", "annual")
    service.financials("AAPL", "balance", "quarterly")
    assert len(provider.calls) == 2


def test_unknown_symbols() -> None:
    with pytest.raises(SymbolNotFound):
        companies(FakeCompanyProvider()).profile("ZZZZ")
    with pytest.raises(SymbolNotFound):
        NewsService([FakeCompanyProvider()], directory()).news("ZZZZ")


def test_news_for_symbol_and_market_with_limit() -> None:
    provider = FakeCompanyProvider()
    service = NewsService([provider], directory(), TTLCache())
    assert len(service.news("AAPL", limit=3)) == 3
    assert service.news(None, limit=5)[0].id == "market-0"
    service.news("AAPL", limit=10)  # cached: no new provider call
    assert provider.calls == [("news", "AAPL"), ("news", "")]


def test_first_success_with_no_providers() -> None:
    with pytest.raises(ProviderError, match="no providers"):
        first_success([], lambda p: p)
