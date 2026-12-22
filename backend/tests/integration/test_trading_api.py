from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.db.session import get_db
from app.main import create_app
from app.services.watchlists import WatchlistService
from tests.fakes import directory, session_iter
from tests.unit.test_trading import Env


@pytest.fixture
def env() -> Env:
    return Env()


@pytest.fixture
def client(env: Env) -> Iterator[TestClient]:
    app = create_app()
    factory = __import__("sqlalchemy.orm", fromlist=["sessionmaker"]).sessionmaker(
        bind=env.db.get_bind(), expire_on_commit=False
    )
    app.dependency_overrides[get_db] = lambda: next(session_iter(factory))
    app.dependency_overrides[deps.get_trading_service] = lambda: env.trading
    app.dependency_overrides[deps.get_watchlist_service] = lambda: WatchlistService(directory())
    with TestClient(app) as c:
        yield c


def test_account_and_settings(client: TestClient) -> None:
    assert client.get("/api/account").json()["cash"] == "100000"
    assert (
        client.patch("/api/account/settings", json={"commission": "0.5"}).json()["commission"]
        == "0.50"
    )
    assert client.patch("/api/account/settings", json={"commission": "99"}).status_code == 422


def test_place_order_and_portfolio(client: TestClient) -> None:
    response = client.post("/api/orders", json={"symbol": "aapl", "side": "buy", "quantity": 10})
    assert response.status_code == 201
    assert response.json()["status"] == "filled"

    portfolio = client.get("/api/portfolio").json()
    assert portfolio["cash"] == "98999.00"
    assert portfolio["positions"][0]["symbol"] == "AAPL"
    assert client.get("/api/transactions").json()[0]["quantity"] == 10
    assert client.get("/api/orders", params={"status": "filled"}).json()[0]["symbol"] == "AAPL"


def test_rejections_explain_why(client: TestClient) -> None:
    response = client.post("/api/orders", json={"symbol": "AAPL", "side": "sell", "quantity": 1})
    assert response.status_code == 422
    assert "at most 0 shares" in response.json()["detail"]
    bad = client.post("/api/orders", json={"symbol": "AAPL", "side": "buy", "quantity": 0})
    assert bad.status_code == 422
    assert (
        client.post(
            "/api/orders", json={"symbol": "ZZZZ", "side": "buy", "quantity": 1}
        ).status_code
        == 404
    )
    assert client.delete("/api/orders/42").status_code == 404


def test_reset(client: TestClient) -> None:
    client.post("/api/orders", json={"symbol": "AAPL", "side": "buy", "quantity": 1})
    body = client.post("/api/account/reset", json={"starting_cash": "50000"}).json()
    assert body["cash"] == "50000.00"
    assert client.get("/api/portfolio").json()["positions"] == []
    assert client.post("/api/account/reset", json={"starting_cash": "5"}).status_code == 422


def test_watchlist_endpoints(client: TestClient) -> None:
    lists = client.get("/api/watchlists").json()
    assert lists[0]["symbols"] == ["SPY", "AAPL", "MSFT"]
    created = client.post("/api/watchlists", json={"name": "Ideas"}).json()
    added = client.post(f"/api/watchlists/{created['id']}/items", json={"symbol": "amzn"}).json()
    assert added["symbols"] == ["AMZN"]
    assert client.delete(f"/api/watchlists/{created['id']}/items/AMZN").json()["symbols"] == []
    assert (
        client.patch(f"/api/watchlists/{created['id']}", json={"name": "New"}).json()["name"]
        == "New"
    )
    assert client.delete(f"/api/watchlists/{created['id']}").status_code == 204
    assert client.post("/api/watchlists", json={"name": ""}).status_code == 422


def test_performance_endpoint(client: TestClient, env: Env) -> None:
    from app.services.performance import PerformanceService

    client.app.dependency_overrides[deps.get_performance_service] = lambda: PerformanceService(  # type: ignore[attr-defined]
        env.trading, env.market, clock=env.clock
    )
    body = client.get("/api/performance").json()
    assert body["benchmark"] == "SPY"
    assert body["starting_cash"] == "100000"
    assert body["points"][-1]["account_return"] == "0.00"


def test_startup_migrates_and_seeds_the_configured_database() -> None:
    # The real lifespan (no overrides) runs against the throwaway test database.
    with TestClient(create_app()) as c:
        assert c.get("/api/account").json()["starting_cash"] == "100000"
