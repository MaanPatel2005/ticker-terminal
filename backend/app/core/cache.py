"""A small in-memory TTL cache with "serve stale on failure".

Why: free APIs have strict rate limits. Caching means repeated page loads don't
re-hit the provider, and if a provider goes down we can still show the last
known data (flagged as stale) instead of an error page.

This lives in one process's memory. In Phase 7 it is replaced by Redis so
several processes can share it.
"""

import logging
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
