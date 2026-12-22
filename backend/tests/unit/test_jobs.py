from sqlalchemy import select

from app.db.models import Order
from app.jobs.scheduler import process_orders_job, snapshot_job, start_scheduler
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
    env.clock.now = MARKET_OPEN.replace(hour=20, minute=10)
    service = PerformanceService(env.trading, env.market, clock=env.clock)
    snapshot_job(sessionmaker(bind=env.db.get_bind()), lambda: service)
    assert "Saved equity snapshot for 2026-06-15" in caplog.text


def test_scheduler_registers_both_jobs() -> None:
    scheduler = start_scheduler(lambda: None, lambda: None, lambda: None)  # type: ignore[arg-type,return-value]
    try:
        job = scheduler.get_job("process-orders")
        assert job is not None
        assert job.trigger.interval.total_seconds() == 60
        snapshot = scheduler.get_job("equity-snapshot")
        assert snapshot is not None
        assert snapshot.trigger.interval.total_seconds() == 900
    finally:
        scheduler.shutdown(wait=False)
