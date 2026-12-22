from sqlalchemy import select

from app.db.models import Order
from app.jobs.scheduler import (
    alerts_job,
    process_orders_job,
    screener_job,
    snapshot_job,
    start_scheduler,
)
from app.schemas.trading import OrderIn
from app.services.trading import TradingService
from tests.fakes import MARKET_CLOSED, MARKET_OPEN
from tests.unit.test_trading import Env


def test_job_fills_queued_orders() -> None:
    env = Env()
    env.clock.now = MARKET_CLOSED
    env.trading.place_order(env.db, OrderIn(symbol="AAPL", side="buy", quantity=1))
    env.clock.now = MARKET_OPEN
    factory = env.db.get_bind()

    from sqlalchemy.orm import sessionmaker

    process_orders_job(sessionmaker(bind=factory), lambda: env.trading)
    env.db.expire_all()
    assert env.db.scalar(select(Order.status)) == "filled"


def test_job_survives_errors(caplog) -> None:  # type: ignore[no-untyped-def]
    def broken() -> TradingService:
        raise RuntimeError("boom")

    process_orders_job(lambda: None, broken)  # type: ignore[arg-type,return-value]
    assert "Order processing job failed" in caplog.text


def test_snapshot_job_survives_errors(caplog) -> None:  # type: ignore[no-untyped-def]
    def broken() -> None:
        raise RuntimeError("boom")

    snapshot_job(lambda: None, broken)  # type: ignore[arg-type,return-value]
    assert "Equity snapshot job failed" in caplog.text


def test_snapshot_job_saves_after_the_close(caplog) -> None:  # type: ignore[no-untyped-def]
    import logging
    from datetime import timedelta

    from sqlalchemy.orm import sessionmaker

    from app.services.performance import PerformanceService

    caplog.set_level(logging.INFO)
    env = Env()
    account = env.trading.account(env.db)
    account.created_at = MARKET_OPEN - timedelta(days=1)
    env.db.commit()
    env.provider.as_of = MARKET_OPEN.replace(hour=20, minute=0)
    env.clock.now = MARKET_OPEN.replace(hour=20, minute=30)
    service = PerformanceService(env.trading, env.market, clock=env.clock)
    snapshot_job(sessionmaker(bind=env.db.get_bind()), lambda: service)
    assert "Saved equity snapshot for 2026-06-15" in caplog.text


def test_scheduler_registers_both_jobs() -> None:
    scheduler = start_scheduler(
        lambda: None, lambda: None, lambda: None, lambda: None, lambda: None
    )  # type: ignore[arg-type,return-value]
    try:
        job = scheduler.get_job("process-orders")
        assert job is not None
        assert job.trigger.interval.total_seconds() == 60
        snapshot = scheduler.get_job("equity-snapshot")
        assert snapshot is not None
        assert snapshot.trigger.interval.total_seconds() == 900
        nightly = scheduler.get_job("screener-nightly")
        assert nightly is not None
        assert "hour='17'" in str(nightly.trigger) and "mon-fri" in str(nightly.trigger)
        alerts = scheduler.get_job("check-alerts")
        assert alerts is not None and alerts.trigger.interval.total_seconds() == 60
        catch_up = scheduler.get_job("screener-catch-up")
        assert catch_up is not None
        assert catch_up.trigger.interval.total_seconds() == 3600
    finally:
        scheduler.shutdown(wait=False)


def test_screener_job(caplog) -> None:  # type: ignore[no-untyped-def]
    import logging

    caplog.set_level(logging.INFO)
    calls: list[str] = []

    class Fake:
        def refresh(self) -> bool:
            calls.append("refresh")
            return True

        def refresh_if_stale(self) -> bool:
            calls.append("stale")
            return False

    screener_job(lambda: Fake())  # type: ignore[arg-type,return-value]
    screener_job(lambda: Fake(), only_if_stale=True)  # type: ignore[arg-type,return-value]
    assert calls == ["refresh", "stale"]
    assert "Screener rebuild started" in caplog.text

    def broken() -> None:
        raise RuntimeError("boom")

    screener_job(broken)  # type: ignore[arg-type]
    assert "Screener job failed" in caplog.text


def test_alerts_job(caplog) -> None:  # type: ignore[no-untyped-def]
    import logging

    from sqlalchemy.orm import sessionmaker

    from tests.unit.test_alerts import Harness

    caplog.set_level(logging.INFO)
    h = Harness()
    h.add("price_above", "95")
    alerts_job(sessionmaker(bind=h.db.get_bind()), lambda: h.service)
    assert "Fired 1 alert(s)" in caplog.text

    def broken() -> None:
        raise RuntimeError("boom")

    alerts_job(lambda: None, broken)  # type: ignore[arg-type]
    assert "Alert check job failed" in caplog.text
