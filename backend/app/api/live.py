"""Live updates over a WebSocket (Phase 7b).

Each browser tab opens one WebSocket to /api/ws and says which symbols it is
showing ({"type": "subscribe", "symbols": [...]}). The hub then pushes:
- {"type": "quote", "quote": {...}}: every few seconds, for subscribed symbols
  whose price or trade time changed (quotes come through the shared cache, so
  many tabs cost no extra provider calls)
- {"type": "notification", ...} and {"type": "account_changed"}: as soon as the
  worker publishes them on the event bus

The browser keeps its regular polling as a fallback when the socket is down.
"""

import asyncio
import contextlib
import logging
from collections.abc import Callable, Iterable
from typing import Any
from urllib.parse import urlsplit

from fastapi import WebSocket, WebSocketDisconnect

from app.core.events import Event, EventBus
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.symbols import SymbolDirectory

logger = logging.getLogger(__name__)

QUOTE_INTERVAL = 5.0
MAX_SYMBOLS = 60


class LiveHub:
    def __init__(
        self,
        market: MarketDataService,
        symbols: SymbolDirectory,
        bus: EventBus,
        quote_interval: float = QUOTE_INTERVAL,
        allowed_origins: Iterable[str] = (),
    ) -> None:
        self._allowed_origins = {o.rstrip("/") for o in allowed_origins}
        self._market = market
        self._symbols = symbols
        self._bus = bus
        self._interval = quote_interval
        self._clients: dict[WebSocket, set[str]] = {}
        self._last_sent: dict[str, tuple[float, str]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task[None] | None = None
        self._stop_listening: Callable[[], None] | None = None

    @property
    def client_count(self) -> int:
        return len(self._clients)

    # ---- lifecycle ----------------------------------------------------
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop_listening = self._bus.listen(self._on_event)
        self._task = asyncio.create_task(self._quote_loop())

    async def stop(self) -> None:
        if self._stop_listening:
            self._stop_listening()
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    def _on_event(self, event: Event) -> None:
        """Called from the bus (possibly another thread): hand over to the event loop."""
        if self._loop is not None and not self._loop.is_closed():
            asyncio.run_coroutine_threadsafe(self.broadcast(event), self._loop)

    # ---- clients ------------------------------------------------------
    def origin_allowed(self, websocket: WebSocket) -> bool:
        """Browsers always send Origin, and CORS does not cover WebSockets, so any
        web page could otherwise connect to this local API and read alert
        notifications. Allow the app's own origin (same host) and the configured
        dev origins. Non-browser clients send no Origin and are allowed."""
        origin = websocket.headers.get("origin")
        if origin is None:
            return True
        origin = origin.rstrip("/")
        if origin in self._allowed_origins:
            return True
        host = websocket.headers.get("host")
        return host is not None and urlsplit(origin).netloc == host

    async def serve(self, websocket: WebSocket) -> None:
        if not self.origin_allowed(websocket):
            logger.warning("Refused a WebSocket from origin %s", websocket.headers.get("origin"))
            await websocket.close(code=1008)  # policy violation
            return
        await websocket.accept()
        self._clients[websocket] = set()
        await websocket.send_json({"type": "hello"})
        try:
            while True:
                message = await websocket.receive_json()
                if message.get("type") == "subscribe":
                    self._clients[websocket] = self._valid(message.get("symbols"))
                    await self._send_quotes_now(websocket)
        except WebSocketDisconnect:
            pass
        except Exception:
            logger.debug("WebSocket closed with an error", exc_info=True)
        finally:
            self._clients.pop(websocket, None)

    def _valid(self, raw: Any) -> set[str]:
        if not isinstance(raw, list):
            return set()
        symbols: set[str] = set()
        for item in raw[:MAX_SYMBOLS]:
            info = self._symbols.get(str(item)) if isinstance(item, str) else None
            if info is not None:
                symbols.add(info.symbol)
        return symbols

    async def broadcast(self, event: Event) -> None:
        for websocket in list(self._clients):
            await self._send(websocket, event)

    async def _send(self, websocket: WebSocket, message: Event) -> None:
        try:
            await websocket.send_json(message)
        except Exception:
            self._clients.pop(websocket, None)

    # ---- quotes -------------------------------------------------------
    async def _fetch(self, symbols: set[str]) -> dict[str, Any]:
        try:
            quotes = await asyncio.to_thread(self._market.quotes, sorted(symbols))
        except (SymbolNotFound, Exception):
            logger.debug("Live quote fetch failed", exc_info=True)
            return {}
        return {q.symbol: q for q in quotes}

    async def _send_quotes_now(self, websocket: WebSocket) -> None:
        """Right after subscribing, send the current quotes so the page is fresh."""
        wanted = self._clients.get(websocket, set())
        if not wanted:
            return
        for quote in (await self._fetch(wanted)).values():
            await self._send(websocket, {"type": "quote", "quote": quote.model_dump(mode="json")})

    async def _quote_loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            await self.push_quote_changes()

    async def push_quote_changes(self) -> int:
        """Send changed quotes to the clients that subscribed to them. Returns messages sent."""
        wanted = set().union(*self._clients.values()) if self._clients else set()
        if not wanted:
            return 0
        quotes = await self._fetch(wanted)
        sent = 0
        for symbol, quote in quotes.items():
            fingerprint = (quote.price, quote.as_of.isoformat())
            if self._last_sent.get(symbol) == fingerprint:
                continue
            self._last_sent[symbol] = fingerprint
            payload = {"type": "quote", "quote": quote.model_dump(mode="json")}
            for websocket, subscribed in list(self._clients.items()):
                if symbol in subscribed:
                    await self._send(websocket, payload)
                    sent += 1
        return sent
