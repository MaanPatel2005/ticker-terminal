from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.db.session import get_db
from app.main import create_app
from tests.fakes import session_iter
from tests.unit.test_screener import Harness


@pytest.fixture
def h() -> Harness:
    return Harness()


@pytest.fixture
def client(h: Harness) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: next(session_iter(h.factory))
    app.dependency_overrides[deps.get_screener_service] = lambda: h.service
    with TestClient(app) as c:
        yield c


def test_status_refresh_and_query(client: TestClient, h: Harness) -> None:
    assert client.get("/api/screener/status").json()["count"] == 0
    response = client.post("/api/screener/refresh")
    assert response.status_code == 202
    assert response.json()["building"] is True
    h.tasks.pop()()

    body = client.post(
        "/api/screener/query",
        json={
            "sectors": ["Information Technology"],
            "ranges": {"pe_ratio": {"max": 100}},
            "sort": "pe_ratio",
            "descending": False,
        },
    ).json()
    assert body["total"] == 2
    assert [r["symbol"] for r in body["rows"]] == ["AAPL", "MSFT"]
    assert "Information Technology" in client.get("/api/screener/sectors").json()


def test_query_validation(client: TestClient) -> None:
    assert client.post("/api/screener/query", json={"sort": "magic"}).status_code == 422
    bad_field = {"ranges": {"password": {"min": 1}}}
    assert client.post("/api/screener/query", json=bad_field).status_code == 422
    assert client.post("/api/screener/query", json={"limit": 0}).status_code == 422


def test_saved_screens(client: TestClient) -> None:
    created = client.post(
        "/api/screener/saved",
        json={"name": "Dividends", "filters": {"ranges": {"dividend_yield": {"min": 3}}}},
    ).json()
    assert client.get("/api/screener/saved").json()[0]["name"] == "Dividends"
    assert client.delete(f"/api/screener/saved/{created['id']}").status_code == 204
    assert client.delete(f"/api/screener/saved/{created['id']}").status_code == 404
