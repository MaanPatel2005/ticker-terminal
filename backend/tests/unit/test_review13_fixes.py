"""Regression tests for the review findings on PR #13 (Phase 7b)."""

import time
from datetime import UTC, date, datetime
from typing import Any

import fakeredis
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core import config
from app.core.cache import make_cache
from app.core.config import Settings
from app.core.events import RedisEventBus
from app.db.session import DataSourceMismatch, check_data_source
from app.providers.fake_provider import FakeDataProvider
from app.services.ranges import MARKET_TZ
from tests.fakes import memory_sessions
from tests.unit.test_live import Harness


# ------------------------------------------- fake and live data never mix
def test_redis_cache_keys_are_split_by_data_source(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = config.get_settings()
    monkeypatch.setattr(settings, "redis_url", "redis://localhost:6399/0")
    monkeypatch.setattr(settings, "data_provider", "live")
    live = make_cache("market")
    monkeypatch.setattr(settings, "data_provider", "fake")
    demo = make_cache("market")
    live_prefix = live._prefix
    demo_prefix = demo._prefix
    assert live_prefix != demo_prefix
    assert "live" in live_prefix and "fake" in demo_prefix
    # A new version prefix, so entries written before this fix are never read.
    assert not live_prefix.startswith("tt:market:")


def test_the_demo_gets_its_own_database_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DATA_PROVIDER", "fake")
    assert Settings(_env_file=None).database_url.endswith("ticker_terminal_demo.db")  # type: ignore[call-arg]
    monkeypatch.setenv("DATA_PROVIDER", "live")
    assert Settings(_env_file=None).database_url.endswith("ticker_terminal.db")  # type: ignore[call-arg]
    monkeypatch.setenv("DATA_PROVIDER", "fake")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///elsewhere.db")
    assert Settings(_env_file=None).database_url == "sqlite:///elsewhere.db"  # type: ignore[call-arg]


def test_a_database_refuses_the_other_data_source() -> None:
    factory = memory_sessions()
    with factory() as db:
        check_data_source(db, "live")  # first start tags the database
        check_data_source(db, "live")  # same source: fine
        with pytest.raises(DataSourceMismatch, match="separate DATABASE_URL"):
            check_data_source(db, "fake")


# ------------------------------------------- Redis outage at startup
def test_listening_starts_even_while_redis_is_down() -> None:
    server = fakeredis.FakeServer()
    healthy = fakeredis.FakeRedis(server=server)

    class FlakyRedis:
        """Refuses connections for the first two attempts."""

        def __init__(self) -> None:
            self.attempts = 0

        def pubsub(self, **kwargs: Any) -> Any:
            self.attempts += 1
            if self.attempts <= 2:
                raise ConnectionError("redis down")
            return healthy.pubsub(**kwargs)

    from app.core import events

    flaky = FlakyRedis()
    original = events.RETRY_SECONDS
    events.RETRY_SECONDS = 0.05
    got: list[dict[str, Any]] = []
    try:
        stop = RedisEventBus(flaky).listen(got.append)  # must not raise
        deadline = time.time() + 3
        while flaky.attempts < 3 and time.time() < deadline:
            time.sleep(0.02)
        time.sleep(0.2)  # let the subscription register
        RedisEventBus(healthy).publish({"type": "account_changed"})
        while not got and time.time() < deadline:
            time.sleep(0.02)
        stop()
    finally:
        events.RETRY_SECONDS = original
    assert got == [{"type": "account_changed"}]


# ------------------------------------------- fake bars follow the NYSE calendar
def test_fake_daily_bars_skip_weekends_and_holidays() -> None:
    # Tuesday Jan 20, 2026, after the close; Monday Jan 19 was Martin Luther King Jr. Day.
    now = datetime(2026, 1, 20, 17, 0, tzinfo=MARKET_TZ).astimezone(UTC)
    bars = FakeDataProvider(clock=lambda: now).get_daily_bars(["AAPL"], "1y")["AAPL"]
    days = [datetime.fromtimestamp(b.time, MARKET_TZ).date() for b in bars]
    assert len(days) == 252
    assert days[-1] == date(2026, 1, 20)
    assert days[-2] == date(2026, 1, 16)  # Friday: no Monday holiday, no weekend
    assert all(d.weekday() < 5 for d in days)
    assert date(2025, 12, 25) not in days

    history = FakeDataProvider(clock=lambda: now).get_history("AAPL", "1d", period="1mo")
    assert all(datetime.fromtimestamp(b.time, MARKET_TZ).weekday() < 5 for b in history)


# ------------------------------------------- WebSocket origin check
@pytest.fixture
def hub_client() -> Any:
    h = Harness()
    h.hub._allowed_origins = {"http://localhost:5173"}
    with TestClient(h.app) as client:
        yield client


def test_other_websites_cannot_open_the_live_socket(hub_client: TestClient) -> None:
    evil = {"origin": "https://evil.example"}
    with (
        pytest.raises(WebSocketDisconnect) as refused,
        hub_client.websocket_connect("/ws", headers=evil),
    ):
        pass
    assert refused.value.code == 1008


def test_the_app_itself_can_open_the_live_socket(hub_client: TestClient) -> None:
    for origin in ("http://localhost:5173", "http://testserver"):
        with hub_client.websocket_connect("/ws", headers={"origin": origin}) as ws:
            assert ws.receive_json() == {"type": "hello"}
    with hub_client.websocket_connect("/ws") as ws:  # no Origin: not a browser
        assert ws.receive_json() == {"type": "hello"}
