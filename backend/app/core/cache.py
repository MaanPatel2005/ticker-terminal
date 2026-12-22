"""A small in-memory TTL cache with "serve stale on failure".

Why: free APIs have strict rate limits. Caching means repeated page loads don't
re-hit the provider, and if a provider goes down we can still show the last
known data (flagged as stale) instead of an error page.

TTLCache lives in one process's memory. RedisCache (below) stores the same
data in Redis so the API and the worker share it; make_cache picks one.
"""

import logging
import pickle
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class _Entry:
    value: Any
    stored_at: float


class TTLCache:
    def __init__(
        self,
        *,
        max_stale_seconds: float = 24 * 3600,
        max_entries: int = 2048,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._entries: OrderedDict[Hashable, _Entry] = OrderedDict()
        self._lock = threading.Lock()
        self._max_stale = max_stale_seconds
        self._max_entries = max_entries
        self._clock = clock

    def get_or_fetch[T](
        self,
        key: Hashable,
        ttl: float,
        fetch: Callable[[], T],
        *,
        fallback_on: tuple[type[Exception], ...] = (Exception,),
    ) -> tuple[T, bool]:
        """Return (value, is_stale).

        Fresh entry -> returned without calling `fetch`.
        Otherwise `fetch` is called. If it raises one of `fallback_on` and an
        entry younger than `max_stale_seconds` exists, that entry is returned
        with is_stale=True; otherwise the exception propagates.
        """
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
        if entry and now - entry.stored_at < ttl:
            return entry.value, False

        try:
            value = fetch()
        except fallback_on:
            if entry and now - entry.stored_at < self._max_stale:
                logger.warning("Serving stale cache for %s after fetch failure", key)
                return entry.value, True
            raise

        with self._lock:
            self._entries.pop(key, None)
            self._entries[key] = _Entry(value, self._clock())
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)  # evict the oldest entry
        return value, False

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


class RedisCache:
    """The same cache as TTLCache, stored in Redis so every process shares it.

    In Docker the API and the worker are separate processes; with Redis a quote
    fetched by one is reused by the other, so free API limits go further.

    Values are pickled. That is only safe because this Redis is private to the
    app (reachable only on the Docker network); never point it at a shared one.
    If Redis is down, the cache steps aside and data is fetched directly.
    """

    def __init__(
        self,
        client: Any,
        namespace: str,
        *,
        max_stale_seconds: float = 24 * 3600,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._redis = client
        self._prefix = f"tt:{namespace}:"
        self._max_stale = max_stale_seconds
        self._clock = clock

    def _key(self, key: Hashable) -> str:
        return self._prefix + repr(key)

    def _read(self, key: str) -> tuple[float, Any] | None:
        try:
            raw = self._redis.get(key)
        except Exception:
            logger.warning("Redis unavailable; fetching without the cache", exc_info=True)
            return None
        if raw is None:
            return None
        stored_at, value = pickle.loads(raw)
        return stored_at, value

    def _write(self, key: str, value: Any) -> None:
        try:
            payload = pickle.dumps((self._clock(), value))
            self._redis.set(key, payload, ex=max(1, int(self._max_stale)))
        except Exception:
            logger.warning("Redis unavailable; value not cached", exc_info=True)

    def get_or_fetch[T](
        self,
        key: Hashable,
        ttl: float,
        fetch: Callable[[], T],
        *,
        fallback_on: tuple[type[Exception], ...] = (Exception,),
    ) -> tuple[T, bool]:
        redis_key = self._key(key)
        entry = self._read(redis_key)
        now = self._clock()
        if entry is not None and now - entry[0] < ttl:
            return entry[1], False
        try:
            value = fetch()
        except fallback_on:
            if entry is not None and now - entry[0] < self._max_stale:
                logger.warning("Serving stale cache for %s after fetch failure", key)
                return entry[1], True
            raise
        self._write(redis_key, value)
        return value, False

    def clear(self) -> None:
        try:
            for key in self._redis.scan_iter(match=self._prefix + "*"):
                self._redis.delete(key)
        except Exception:
            logger.warning("Redis unavailable; cache not cleared", exc_info=True)


Cache = TTLCache | RedisCache


# Bump when the meaning of cached values changes, so old entries are never reused.
CACHE_VERSION = 2


def cache_namespace(namespace: str, data_provider: str) -> str:
    """Redis keys are split by data source: a demo (fake data) and a live app that
    share one Redis must never serve each other's prices."""
    return f"v{CACHE_VERSION}:{data_provider}:{namespace}"


def make_cache(namespace: str, *, max_entries: int = 2048) -> Cache:
    """A Redis cache when REDIS_URL is set, otherwise an in-memory one."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.redis_url:
        return TTLCache(max_entries=max_entries)
    import redis

    return RedisCache(
        redis.Redis.from_url(settings.redis_url, socket_timeout=2),
        cache_namespace(namespace, settings.data_provider),
    )
