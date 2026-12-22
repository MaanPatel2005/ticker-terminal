"""Background jobs, run inside the API process with APScheduler.

- Every 60 seconds: expire, trigger, and fill waiting orders (Phase 4a/4b).
- Every 15 minutes: after a market close, save that day's equity snapshot (4c).

In Phase 7 these move to a separate worker process.
"""

import logging
from collections.abc import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session, sessionmaker

from app.services.performance import PerformanceService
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


def snapshot_job(
    session_factory: sessionmaker[Session], performance: Callable[[], PerformanceService]
) -> None:
    try:
        with session_factory() as db:
            snapshot = performance().record_snapshot(db)
            # Log inside the session: after it closes the object may be expired.
            if snapshot:
                logger.info("Saved equity snapshot for %s: $%s", snapshot.date, snapshot.equity)
    except Exception:
        logger.exception("Equity snapshot job failed")


def start_scheduler(
    session_factory: sessionmaker[Session],
    trading: Callable[[], TradingService],
    performance: Callable[[], PerformanceService],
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
    scheduler.add_job(
        snapshot_job,
        "interval",
        minutes=15,
        args=[session_factory, performance],
        id="equity-snapshot",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    return scheduler
