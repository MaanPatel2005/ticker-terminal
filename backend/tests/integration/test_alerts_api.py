from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.db.session import get_db
from app.main import create_app
from tests.fakes import session_iter
from tests.unit.test_alerts import Harness


@pytest.fixture
def h() -> Harness:
    return Harness()


@pytest.fixture
def client(h: Harness) -> Iterator[TestClient]:
    app = create_app()
    factory = sessionmaker(bind=h.db.get_bind(), expire_on_commit=False)
    app.dependency_overrides[get_db] = lambda: next(session_iter(factory))
    app.dependency_overrides[deps.get_alert_service] = lambda: h.service
    with TestClient(app) as c:
        yield c


def test_alert_lifecycle(client: TestClient, h: Harness) -> None:
    created = client.post(
        "/api/alerts", json={"symbol": "aapl", "condition": "price_above", "threshold": "95"}
    )
    assert created.status_code == 201
    alert = created.json()
    assert (alert["symbol"], alert["active"]) == ("AAPL", True)

    h.service.check(h.db)  # the background job's work
    notes = client.get("/api/notifications").json()
    assert notes["unread"] == 1
    assert notes["items"][0]["title"] == "AAPL is above $95.00"

    assert client.post(f"/api/notifications/{notes['items'][0]['id']}/read").json()["read_at"]
    assert client.post("/api/notifications/read-all").json() == {"marked": 0}
    rearmed = client.patch(f"/api/alerts/{alert['id']}", json={"active": True}).json()
    assert rearmed["active"] is True
    assert client.get("/api/alerts").json()[0]["id"] == alert["id"]
    assert client.delete(f"/api/alerts/{alert['id']}").status_code == 204
    assert client.delete(f"/api/alerts/{alert['id']}").status_code == 404


def test_alert_validation(client: TestClient) -> None:
    bad = [
        {"symbol": "AAPL", "condition": "price_above", "threshold": "-1"},
        {"symbol": "AAPL", "condition": "moon", "threshold": "1"},
        {"symbol": "AAPL", "condition": "day_move", "threshold": "500"},
    ]
    for body in bad:
        assert client.post("/api/alerts", json=body).status_code == 422
    unknown = {"symbol": "ZZZZ", "condition": "price_above", "threshold": "1"}
    assert client.post("/api/alerts", json=unknown).status_code == 404
    assert client.get("/api/notifications", params={"limit": 0}).status_code == 422
