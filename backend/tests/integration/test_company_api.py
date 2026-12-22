from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.core.cache import TTLCache
from app.main import create_app
from app.services.company import CompanyService
from app.services.news import NewsService
from tests.fakes import FakeCompanyProvider, directory


@pytest.fixture
def provider() -> FakeCompanyProvider:
    return FakeCompanyProvider()


@pytest.fixture
def client(provider: FakeCompanyProvider) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[deps.get_company_service] = lambda: CompanyService(
        [provider], [provider], directory(), TTLCache()
    )
    app.dependency_overrides[deps.get_news_service] = lambda: NewsService(
        [provider], directory(), TTLCache()
    )
    with TestClient(app) as c:
        yield c


def test_profile(client: TestClient) -> None:
    body = client.get("/api/company/AAPL/profile").json()
    assert body["name"] == "Apple Inc."
    assert body["stats"]["pe_ratio"] is None


def test_financials(client: TestClient) -> None:
    body = client.get(
        "/api/company/AAPL/financials", params={"statement": "cashflow", "period": "quarterly"}
    ).json()
    assert body["statement"] == "cashflow"
    assert body["period"] == "quarterly"
    assert body["rows"][0]["values"] == [100.0]


def test_financials_validation_and_etf(client: TestClient) -> None:
    assert client.get("/api/company/AAPL/financials?statement=nope").status_code == 422
    response = client.get("/api/company/SPY/financials")
    assert response.status_code == 404
    assert "ETF" in response.json()["detail"]


def test_news(client: TestClient) -> None:
    assert len(client.get("/api/news", params={"symbol": "AAPL", "limit": 4}).json()) == 4
    assert client.get("/api/news").json()[0]["id"] == "market-0"
    assert client.get("/api/news", params={"symbol": "ZZZZ"}).status_code == 404
    assert client.get("/api/news", params={"limit": 99}).status_code == 422


def test_outage_is_503(client: TestClient, provider: FakeCompanyProvider) -> None:
    provider.fail = True
    assert client.get("/api/company/AAPL/profile").status_code == 503


def test_real_wiring_without_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for fn in (deps._finnhub, deps.get_company_service, deps.get_news_service):
        fn.cache_clear()
    monkeypatch.setattr(deps.get_settings(), "finnhub_api_key", "")
    monkeypatch.setattr(deps.get_settings(), "sec_user_agent", "")
    assert [p.name for p in deps.get_company_service()._financials] == ["yfinance"]
    assert [p.name for p in deps.get_news_service()._providers] == ["yfinance"]

    for fn in (deps._finnhub, deps.get_company_service, deps.get_news_service):
        fn.cache_clear()
    monkeypatch.setattr(deps.get_settings(), "finnhub_api_key", "k")
    monkeypatch.setattr(deps.get_settings(), "sec_user_agent", "ua")
    assert [p.name for p in deps.get_company_service()._financials] == ["sec-edgar", "yfinance"]
    assert [p.name for p in deps.get_news_service()._providers] == ["finnhub", "yfinance"]
    for fn in (deps._finnhub, deps.get_company_service, deps.get_news_service):
        fn.cache_clear()
