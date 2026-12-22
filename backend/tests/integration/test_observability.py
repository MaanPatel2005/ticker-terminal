"""Structured logs, request ids and Prometheus metrics."""

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.logging import (
    HANDLER_NAME,
    JsonFormatter,
    RequestIdFilter,
    configure_logging,
    request_id,
)
from app.core.metrics import PROVIDER_ERRORS, REQUESTS
from app.db.session import run_migrations
from app.providers.base import ProviderError
from app.services.fallback import first_success


def _record(message: str, **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, message, None, None)
    record.__dict__.update(extra)
    RequestIdFilter().filter(record)
    return record


def _count(method: str, route: str, status: str) -> float:
    return REQUESTS.labels(method, route, status)._value.get()


def test_json_lines_carry_extras_and_the_request_id() -> None:
    token = request_id.set("abc123")
    try:
        line = json.loads(JsonFormatter().format(_record("hello", symbol="AAPL")))
    finally:
        request_id.reset(token)
    assert line["message"] == "hello"
    assert line["level"] == "INFO" and line["logger"] == "app.test"
    assert line["symbol"] == "AAPL" and line["request_id"] == "abc123"
    # Outside a request there is no id field at all.
    assert "request_id" not in json.loads(JsonFormatter().format(_record("idle")))


def test_json_lines_include_exceptions() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        record = _record("failed")
        record.exc_info = sys.exc_info()
    line = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in line["exception"]


def test_configuring_twice_keeps_one_handler_and_leaves_others_alone() -> None:
    root = logging.getLogger()
    other = logging.NullHandler()
    root.addHandler(other)
    try:
        configure_logging("INFO", "json")
        configure_logging("INFO", "text")
        ours = [h for h in root.handlers if h.get_name() == HANDLER_NAME]
        assert len(ours) == 1
        assert not isinstance(ours[0].formatter, JsonFormatter)
        assert other in root.handlers
        assert logging.getLogger("uvicorn.access").disabled
    finally:
        root.removeHandler(other)


def test_requests_get_an_id_and_are_counted_by_route(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    before = _count("GET", "/api/quotes/{symbol}", "200")
    with caplog.at_level(logging.INFO, logger="app.requests"):
        response = client.get("/api/quotes/AAPL")
    assert response.status_code == 200
    rid = response.headers["x-request-id"]
    assert len(rid) == 12
    assert _count("GET", "/api/quotes/{symbol}", "200") == before + 1

    logged = [r for r in caplog.records if r.name == "app.requests"]
    assert logged[-1].__dict__["route"] == "/api/quotes/{symbol}"
    assert logged[-1].__dict__["status"] == 200
    assert logged[-1].__dict__["request_id"] == rid


def test_a_safe_incoming_request_id_is_kept_and_an_unsafe_one_replaced(
    client: TestClient,
) -> None:
    kept = client.get("/api/health", headers={"X-Request-ID": "nginx-42.a"})
    assert kept.headers["x-request-id"] == "nginx-42.a"
    replaced = client.get("/api/health", headers={"X-Request-ID": "bad id\nwith newline"})
    assert replaced.headers["x-request-id"] != "bad id\nwith newline"


def test_unknown_paths_share_one_metric_series(client: TestClient) -> None:
    before = _count("GET", "unmatched", "404")
    client.get("/api/nope/1")
    client.get("/api/nope/2")
    assert _count("GET", "unmatched", "404") == before + 2


def test_metrics_endpoint_serves_prometheus_text(client: TestClient) -> None:
    client.get("/api/quotes/AAPL")
    response = client.get("/api/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert 'tt_http_requests_total{method="GET",route="/api/quotes/{symbol}",status="200"}' in body
    assert "tt_http_request_duration_seconds_bucket" in body
    assert "tt_live_clients" in body


def test_startup_migrations_keep_the_app_log_format(tmp_path: Path) -> None:
    root = logging.getLogger()
    before = list(root.handlers)
    run_migrations(f"sqlite:///{tmp_path / 'fresh.db'}")
    # alembic.ini has its own logging section; applying it would swap our
    # (possibly JSON) handler for its plain-text one.
    assert root.handlers == before


def test_provider_failures_are_counted() -> None:
    class Broken:
        name = "broken-test"

    class Working:
        name = "working-test"

    def call(p: Broken | Working) -> str:
        if isinstance(p, Broken):
            raise ProviderError("down")
        return "ok"

    counter = PROVIDER_ERRORS.labels("broken-test")
    before = counter._value.get()
    assert first_success([Broken(), Working()], call) == "ok"
    assert counter._value.get() == before + 1
