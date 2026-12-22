import asyncio
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any

import fakeredis
import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient

from app.api.live import LiveHub
from app.core.cache import TTLCache
from app.core.events import InMemoryEventBus, RedisEventBus
from app.services.market_data import MarketDataService
from tests.fakes import FIXED_NOW, FakeProvider, directory


# ---------------------------------------------------------------- event buses
def test_in_memory_bus_delivers_and_isolates_failing_listeners() -> None:
    bus = InMemoryEventBus()
    got: list[dict[str, Any]] = []

    def broken(event: dict[str, Any]) -> None:
        raise RuntimeError("listener bug")

    bus.listen(broken)
    stop = bus.listen(got.append)
    bus.publish({"type": "account_changed"})
    assert got == [{"type": "account_changed"}]
    stop()
    bus.publish({"type": "account_changed"})
    assert len(got) == 1


def test_redis_bus_crosses_processes() -> None:
    server = fakeredis.FakeServer()
    worker_side = RedisEventBus(fakeredis.FakeRedis(server=server))
    api_side = RedisEventBus(fakeredis.FakeRedis(server=server))
    got: list[dict[str, Any]] = []
    stop = api_side.listen(got.append)
    time.sleep(0.1)  # let the subscription register
    worker_side.publish({"type": "notification", "notification": {"id": 1}})
    deadline = time.time() + 3
    while not got and time.time() < deadline:
        time.sleep(0.05)
    stop()
    assert got == [{"type": "notification", "notification": {"id": 1}}]


def test_redis_publish_never_raises() -> None:
    class Down:
        def publish(self, *args: Any) -> None:
            raise ConnectionError("redis down")

    RedisEventBus(Down()).publish({"type": "account_changed"})  # logged, not raised


# ---------------------------------------------------------------- publishers
def test_alert_check_and_order_engine_publish_events() -> None:
    from tests.unit.test_alerts import Harness

    bus = InMemoryEventBus()
    events: list[dict[str, Any]] = []
    bus.listen(events.append)
    h = Harness()
    h.service._events = bus
    h.env.trading._events = bus

    h.add("price_above", "95")
    h.service.check(h.db)
    assert events[0]["type"] == "notification"
    assert events[0]["notification"]["title"] == "AAPL is above $95.00"

    h.env.order("buy", 1)
    assert events[-1] == {"type": "account_changed"}
    from decimal import Decimal

    h.env.trading.reset(h.db, Decimal("1000"))
    assert events[-1] == {"type": "account_changed"}


# ---------------------------------------------------------------- live hub
class Harness:
    def __init__(self) -> None:
        self.provider = FakeProvider(price=100.0)
        market = MarketDataService(
            [self.provider], directory(), TTLCache(), clock=lambda: FIXED_NOW
        )
        market._cache = _NoCache()  # type: ignore[assignment]
        self.bus = InMemoryEventBus()
        # A long interval: tests trigger pushes themselves.
        self.hub = LiveHub(market, directory(), self.bus, quote_interval=3600)
        hub = self.hub

        @asynccontextmanager
        async def lifespan(_: FastAPI) -> AsyncIterator[None]:
            await hub.start()
            yield
            await hub.stop()

        app = FastAPI(lifespan=lifespan)

        @app.websocket("/ws")
        async def ws(websocket: WebSocket) -> None:
            await hub.serve(websocket)

        @app.post("/push")
        async def push() -> dict[str, int]:
            return {"sent": await self.hub.push_quote_changes()}

        self.app = app


class _NoCache:
    def get_or_fetch(self, key, ttl, fetch, *, fallback_on=(Exception,)):  # type: ignore[no-untyped-def]
        return fetch(), False


@pytest.fixture
def live() -> Iterator[tuple[Harness, TestClient]]:
    h = Harness()
    with TestClient(h.app) as client:
        yield h, client


def test_subscribe_sends_current_quotes_and_drops_unknown_symbols(
    live: tuple[Harness, TestClient],
) -> None:
    h, client = live
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "hello"}
        ws.send_json({"type": "subscribe", "symbols": ["aapl", "ZZZZ", 42]})
        message = ws.receive_json()
        assert message["type"] == "quote"
        assert message["quote"]["symbol"] == "AAPL"
        assert h.hub.client_count == 1


def test_only_changed_quotes_are_pushed(live: tuple[Harness, TestClient]) -> None:
    h, client = live
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "subscribe", "symbols": ["AAPL"]})
        ws.receive_json()  # the initial quote
        assert client.post("/push").json() == {"sent": 1}  # first push: new to the hub
        ws.receive_json()
        assert client.post("/push").json() == {"sent": 0}  # unchanged
        h.provider.price = 101.0
        assert client.post("/push").json() == {"sent": 1}
        assert ws.receive_json()["quote"]["price"] == 101.0


def test_bus_events_reach_every_client(live: tuple[Harness, TestClient]) -> None:
    h, client = live
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        a.receive_json()
        b.receive_json()
        h.bus.publish({"type": "account_changed"})
        assert a.receive_json() == {"type": "account_changed"}
        assert b.receive_json() == {"type": "account_changed"}


def test_disconnected_clients_are_forgotten(live: tuple[Harness, TestClient]) -> None:
    h, client = live
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
    deadline = time.time() + 2
    while h.hub.client_count and time.time() < deadline:
        time.sleep(0.02)
    assert h.hub.client_count == 0
    assert asyncio.run(h.hub.push_quote_changes()) == 0
