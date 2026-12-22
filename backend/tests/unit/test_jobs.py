from sqlalchemy import select

from app.db.models import Order
from app.jobs.scheduler import process_orders_job, start_scheduler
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


def test_scheduler_registers_the_order_job() -> None:
    scheduler = start_scheduler(lambda: None, lambda: None)  # type: ignore[arg-type,return-value]
    try:
        job = scheduler.get_job("process-orders")
        assert job is not None
        assert job.trigger.interval.total_seconds() == 60
    finally:
        scheduler.shutdown(wait=False)
