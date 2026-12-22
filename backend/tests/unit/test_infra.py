import threading
import time
from typing import Any

import fakeredis
import pytest
from sqlalchemy import create_engine

from app.core.cache import RedisCache, TTLCache, make_cache
from app.core.locks import ProcessLock


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


# ---------------------------------------------------------------- RedisCache
@pytest.fixture
def redis_client() -> Any:
    return fakeredis.FakeRedis()


def test_redis_cache_is_shared_between_instances(redis_client: Any) -> None:
    clock = Clock()
    api = RedisCache(redis_client, "market", clock=clock)
    worker = RedisCache(redis_client, "market", clock=clock)  # another process
    calls: list[int] = []

    def fetch() -> dict[str, int]:
        calls.append(1)
        return {"price": 100}

    assert api.get_or_fetch(("quote", "AAPL"), 30, fetch) == ({"price": 100}, False)
    assert worker.get_or_fetch(("quote", "AAPL"), 30, fetch) == ({"price": 100}, False)
    assert calls == [1]


def test_redis_cache_expires_and_serves_stale(redis_client: Any) -> None:
    clock = Clock()
    cache = RedisCache(redis_client, "market", clock=clock, max_stale_seconds=100)
    cache.get_or_fetch("k", 10, lambda: "old")
    clock.now += 20
    assert cache.get_or_fetch("k", 10, lambda: "new") == ("new", False)

    clock.now += 20

    def down() -> str:
        raise ConnectionError("provider down")

    assert cache.get_or_fetch("k", 10, down, fallback_on=(ConnectionError,)) == ("new", True)
    clock.now += 200
    with pytest.raises(ConnectionError):
        cache.get_or_fetch("k", 10, down, fallback_on=(ConnectionError,))


def test_redis_cache_namespaces_and_clear(redis_client: Any) -> None:
    a = RedisCache(redis_client, "a")
    b = RedisCache(redis_client, "b")
    a.get_or_fetch("k", 60, lambda: 1)
    assert b.get_or_fetch("k", 60, lambda: 2) == (2, False)
    a.clear()
    assert a.get_or_fetch("k", 60, lambda: 3) == (3, False)
    assert b.get_or_fetch("k", 60, lambda: 4) == (2, False)


class BrokenRedis:
    def get(self, key: str) -> None:
        raise ConnectionError("redis is down")

    def set(self, *args: Any, **kwargs: Any) -> None:
        raise ConnectionError("redis is down")

    def scan_iter(self, **kwargs: Any) -> Any:
        raise ConnectionError("redis is down")


def test_redis_outage_falls_back_to_fetching() -> None:
    cache = RedisCache(BrokenRedis(), "market")
    assert cache.get_or_fetch("k", 60, lambda: "fresh") == ("fresh", False)
    cache.clear()  # does not raise


def test_make_cache_picks_redis_only_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config

    monkeypatch.setattr(config.get_settings(), "redis_url", "")
    assert isinstance(make_cache("x"), TTLCache)
    monkeypatch.setattr(config.get_settings(), "redis_url", "redis://localhost:6399/0")
    assert isinstance(make_cache("x"), RedisCache)


# ---------------------------------------------------------------- ProcessLock
def test_process_lock_on_sqlite_is_a_thread_lock() -> None:
    lock = ProcessLock(create_engine("sqlite://"))
    assert lock.cross_process is False
    order: list[str] = []

    def other() -> None:
        with lock:
            order.append("other")

    with lock:
        t = threading.Thread(target=other)
        t.start()
        time.sleep(0.05)
        order.append("first")
    t.join()
    assert order == ["first", "other"]


def test_process_lock_releases_on_error() -> None:
    lock = ProcessLock()
    with pytest.raises(RuntimeError), lock:
        raise RuntimeError("boom")
    with lock:  # not stuck
        pass


# ---------------------------------------------------------------- worker
def test_worker_runs_jobs_until_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    from app import worker

    started: list[int] = []

    class FakeScheduler:
        def get_jobs(self) -> list[int]:
            return [1, 2, 3]

        def shutdown(self, wait: bool) -> None:
            started.append(-1)

    monkeypatch.setattr(
        worker, "start_scheduler", lambda *a: started.append(len(a)) or FakeScheduler()
    )
    monkeypatch.setattr(worker, "seed", lambda db: None)  # the API migrates and seeds first
    stop = threading.Event()
    stop.set()
    worker.run(stop)
    assert started == [5, -1]  # five job factories passed, then shut down
