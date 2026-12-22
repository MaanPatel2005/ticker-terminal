"""Request metrics and logs (Prometheus format at GET /api/metrics).

The middleware times every HTTP request and records it under its route
template ("/api/quotes/{symbol}", not "/api/quotes/AAPL"), so the number of
metric series stays small no matter which symbols people open.
"""

import logging
import re
import time
import uuid
from typing import Any

from prometheus_client import Counter, Gauge, Histogram
from starlette.routing import Match
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id

logger = logging.getLogger("app.requests")

REQUESTS = Counter("tt_http_requests_total", "HTTP requests handled", ["method", "route", "status"])
LATENCY = Histogram(
    "tt_http_request_duration_seconds",
    "Time to handle an HTTP request",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
PROVIDER_ERRORS = Counter(
    "tt_provider_errors_total", "Failed calls to a market data source", ["provider"]
)
LIVE_CLIENTS = Gauge("tt_live_clients", "Browser tabs connected for live updates")

# Polled constantly by the browser and by monitoring, so logged at DEBUG only.
QUIET_ROUTES = {"/api/health", "/api/metrics"}

# Accept a caller's request id (e.g. from nginx) only if it looks harmless.
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def route_template(scope: Scope) -> str:
    """The path pattern of the route that matches this request."""
    app = scope.get("app")
    for route in getattr(getattr(app, "router", None), "routes", []):
        match, _ = route.matches(scope)
        if match == Match.FULL:
            return str(getattr(route, "path", "unknown"))
    return "unmatched"


class RequestMetricsMiddleware:
    """Give each request an id, then log and count it with its duration."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        incoming = headers.get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex[:12]
        token = request_id.set(rid)
        status = 500
        started = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message.setdefault("headers", [])
                message["headers"] = [*message["headers"], (b"x-request-id", rid.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            elapsed = time.perf_counter() - started
            method = scope["method"]
            route = route_template(scope)
            REQUESTS.labels(method, route, str(status)).inc()
            LATENCY.labels(method, route).observe(elapsed)
            fields: dict[str, Any] = {
                "request_id": rid,
                "method": method,
                "path": scope["path"],
                "route": route,
                "status": status,
                "duration_ms": round(elapsed * 1000, 1),
            }
            level = logging.DEBUG if route in QUIET_ROUTES and status < 400 else logging.INFO
            logger.log(
                level,
                "%s %s %s %.1fms",
                method,
                scope["path"],
                status,
                fields["duration_ms"],
                extra=fields,
            )
            request_id.reset(token)
