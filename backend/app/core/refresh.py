"""Stale-while-revalidate: serve the last value instantly, refresh it in the background.

Why: building the S&P 500 snapshot downloads ~500 tickers and takes ~15 s.
Blocking a page on that every few minutes would feel broken. Instead the
first request waits once; after that, an expired value is still returned
right away while one background thread builds the next one.
"""

import logging
import threading
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


def _thread(task: Callable[[], None]) -> None:
    threading.Thread(target=task, daemon=True).start()


class BackgroundRefresh[T]:
    def __init__(
        self,
        fetch: Callable[[], T],
        ttl: Callable[[], float],
        *,
        clock: Callable[[], float] = time.monotonic,
        run_in_background: Callable[[Callable[[], None]], None] = _thread,
    ) -> None:
        self._fetch = fetch
        self._ttl = ttl
        self._clock = clock
        self._run = run_in_background
        self._value: T | None = None
        self._stored_at = 0.0
        self._refreshing = False
        self._lock = threading.Lock()  # guards state
        self._fetch_lock = threading.Lock()  # only one fetch at a time

    def get(self) -> tuple[T, bool]:
        """Return (value, refreshing). Blocks only when there is no value yet."""
        with self._lock:
            value = self._value
            fresh = value is not None and self._clock() - self._stored_at < self._ttl()
            if value is not None and not fresh and not self._refreshing:
                self._refreshing = True
                self._run(self._refresh)
            if value is not None:
                return value, self._refreshing

        with self._fetch_lock:  # first load: everyone waits for one fetch
            if self._value is None:
                self._store(self._fetch())
            assert self._value is not None
            return self._value, False

    def _store(self, value: T) -> None:
        with self._lock:
            self._value = value
            self._stored_at = self._clock()

    def _refresh(self) -> None:
        try:
            with self._fetch_lock:
                self._store(self._fetch())
        except Exception:
            logger.exception("Background refresh failed; keeping the previous value")
        finally:
            with self._lock:
                self._refreshing = False
