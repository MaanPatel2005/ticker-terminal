from fastapi.testclient import TestClient

from app.api import deps
from tests.fakes import FakeProvider


def test_search(client: TestClient) -> None:
    response = client.get("/api/search", params={"q": "app"})
    assert response.status_code == 200
    assert response.json()[0] == {
        "symbol": "AAPL",
        "name": "Apple Inc.",
        "type": "stock",
        "category": "Information Technology",
        "cik": "0000320193",
    }


def test_get_quote(client: TestClient) -> None:
    body = client.get("/api/quotes/aapl").json()
    assert body["symbol"] == "AAPL"
    assert body["name"] == "Apple Inc."
    assert body["price"] == 100
    assert body["delayed"] is True
    assert body["stale"] is False


def test_unknown_symbol_is_404(client: TestClient) -> None:
    response = client.get("/api/quotes/ZZZZ")
    assert response.status_code == 404
    assert "ZZZZ" in response.json()["detail"]


def test_malformed_symbol_is_422(client: TestClient) -> None:
    assert client.get("/api/quotes/not_a_symbol!").status_code == 422


def test_provider_outage_is_503(client: TestClient, provider: FakeProvider) -> None:
    provider.fail = True
    response = client.get("/api/quotes/AAPL")
    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"]


def test_batch_quotes(client: TestClient) -> None:
    body = client.get("/api/quotes", params={"symbols": "AAPL, MSFT,ZZZZ"}).json()
    assert [q["symbol"] for q in body] == ["AAPL", "MSFT"]


def test_batch_quotes_limit(client: TestClient) -> None:
    symbols = ",".join(["AAPL"] * 26)
    assert client.get("/api/quotes", params={"symbols": symbols}).status_code == 422


def test_history_with_indicators(client: TestClient) -> None:
    body = client.get("/api/history/AAPL", params={"range": "1d", "indicators": "sma20"}).json()
    assert body["range"] == "1D"
    assert body["interval"] == "5m"
    assert len(body["bars"]) == 3
    assert body["indicators"] == {"sma20": []}  # only 3 bars, so no SMA 20 values yet


def test_history_rejects_bad_range_and_indicator(client: TestClient) -> None:
    assert client.get("/api/history/AAPL", params={"range": "2Y"}).status_code == 422
    response = client.get("/api/history/AAPL", params={"indicators": "sma20,magic"})
    assert response.status_code == 422
    assert "magic" in response.json()["detail"]


def test_real_dependencies_build_without_network(monkeypatch: object) -> None:
    deps.get_market_data_service.cache_clear()
    service = deps.get_market_data_service()
    assert service is deps.get_market_data_service()
    assert len(deps.get_symbol_directory()) > 500
    deps.get_market_data_service.cache_clear()
