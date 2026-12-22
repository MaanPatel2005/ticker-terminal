"""An event bus for "something changed" messages (Phase 7b).

Publishers: the alert check ("notification") and the order engine
("account_changed"). The API's live hub listens and pushes events to browsers
over WebSockets.

In Docker the worker and the API are separate processes, so events travel
through a Redis pub/sub channel. Without Redis everything runs in one process
and an in-memory bus is enough. Publishing never raises: a lost event only
means the browser picks the change up on its next regular refresh.
"""

import contextlib
import json
import logging
import threading
from collections.abc import Callable
from functools import lru_cache
from typing import Any, Protocol

logger = logging.getLogger(__name__)

Event = dict[str, Any]
CHANNEL = "tt:events"
RETRY_SECONDS = 2.0


class EventBus(Protocol):
    def publish(self, event: Event) -> None: ...

    def listen(self, callback: Callable[[Event], None]) -> Callable[[], None]:
        """Call `callback` for every event; returns a function that stops listening."""
        ...


class InMemoryEventBus:
    def __init__(self) -> None:
        self._listeners: list[Callable[[Event], None]] = []
        self._lock = threading.Lock()

    def publish(self, event: Event) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(event)
            except Exception:
                logger.exception("Event listener failed")

    def listen(self, callback: Callable[[Event], None]) -> Callable[[], None]:
        with self._lock:
            self._listeners.append(callback)

        def stop() -> None:
            with self._lock:
                if callback in self._listeners:
                    self._listeners.remove(callback)

        return stop


class RedisEventBus:
    def __init__(self, client: Any, channel: str = CHANNEL) -> None:
        self._redis = client
        self._channel = channel

    def publish(self, event: Event) -> None:
        try:
            self._redis.publish(self._channel, json.dumps(event, default=str))
        except Exception:
            logger.warning("Could not publish event %s", event.get("type"), exc_info=True)

    def listen(self, callback: Callable[[Event], None]) -> Callable[[], None]:
        """Listen on a background thread. Connecting happens there too, with retries,
        so a Redis outage never blocks the API from starting: REST keeps working
        and pushed events begin once Redis is back."""
        stopped = threading.Event()
        state: dict[str, Any] = {"pubsub": None}

        def drop() -> None:
            with contextlib.suppress(Exception):
                if state["pubsub"] is not None:
                    state["pubsub"].close()
            state["pubsub"] = None

        def run() -> None:
            while not stopped.is_set():
                try:
                    if state["pubsub"] is None:
                        pubsub = self._redis.pubsub(ignore_subscribe_messages=True)
                        state["pubsub"] = pubsub
                        pubsub.subscribe(self._channel)
                    message = state["pubsub"].get_message(timeout=1.0)
                except Exception:
                    logger.warning("Redis event listener error; retrying", exc_info=True)
                    drop()
                    stopped.wait(RETRY_SECONDS)
                    continue
                if message and message.get("type") == "message":
                    try:
                        callback(json.loads(message["data"]))
                    except Exception:
                        logger.exception("Event listener failed")

        thread = threading.Thread(target=run, name="event-listener", daemon=True)
        thread.start()

        def stop() -> None:
            stopped.set()
            thread.join(timeout=3)
            drop()

        return stop


@lru_cache
def get_event_bus() -> EventBus:
    """Redis pub/sub when REDIS_URL is set, otherwise one in-memory bus per process."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.redis_url:
        return InMemoryEventBus()
    import redis

    # One channel per data source, like the cache: a demo sharing Redis with the
    # live app must not push its fills and alerts to the live app's browsers.
    return RedisEventBus(
        redis.Redis.from_url(settings.redis_url, socket_timeout=5),
        channel_for(settings.data_provider),
    )


def channel_for(data_provider: str) -> str:
    return f"{CHANNEL}:{data_provider}"
