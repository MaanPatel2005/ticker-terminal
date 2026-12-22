"""Background jobs, run inside the API process with APScheduler.

Phase 4: fill queued orders once the market opens (every 60 seconds).
In Phase 7 these move to a separate worker process.
"""

import logging
from collections.abc import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session, sessionmaker

from app.services.trading import TradingService

logger = logging.getLogger(__name__)


def process_orders_job(
    session_factory: sessionmaker[Session], trading: Callable[[], TradingService]
) -> None:
    try:
        with session_factory() as db:
            filled = trading().process_pending(db)
        if filled:
            logger.info("Filled %d queued order(s)", filled)
    except Exception:
        # A failing run must not stop the scheduler; the next run retries.
        logger.exception("Order processing job failed")


def start_scheduler(
    session_factory: sessionmaker[Session], trading: Callable[[], TradingService]
) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        process_orders_job,
        "interval",
        seconds=60,
        args=[session_factory, trading],
        id="process-orders",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    return scheduler
