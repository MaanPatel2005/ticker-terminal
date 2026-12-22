"""Background jobs, run inside the API process with APScheduler.

- Every 60 seconds: expire, trigger, and fill waiting orders (Phase 4a/4b),
  and check price alerts (Phase 6).
- Every 15 minutes: after a market close, save that day's equity snapshot (4c).
- Weekdays at 5:15 PM ET: rebuild the S&P 500 screener data (Phase 5).
- Every hour (first run at startup): rebuild the screener data only if it is
  missing or old, which also retries a build that failed (e.g. rate limits).

In Phase 7 these move to a separate worker process.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session, sessionmaker

from app.services.alerts import AlertService
from app.services.performance import PerformanceService
from app.services.screener import ScreenerService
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


def alerts_job(session_factory: sessionmaker[Session], alerts: Callable[[], AlertService]) -> None:
    try:
        with session_factory() as db:
            fired = alerts().check(db)
        if fired:
            logger.info("Fired %d alert(s)", fired)
    except Exception:
        logger.exception("Alert check job failed")


def screener_job(screener: Callable[[], ScreenerService], *, only_if_stale: bool = False) -> None:
    try:
        service = screener()
        started = service.refresh_if_stale() if only_if_stale else service.refresh()
        if started:
            logger.info("Screener rebuild started")
    except Exception:
        logger.exception("Screener job failed")


def start_scheduler(
    session_factory: sessionmaker[Session],
    trading: Callable[[], TradingService],
    performance: Callable[[], PerformanceService],
    screener: Callable[[], ScreenerService],
    alerts: Callable[[], AlertService],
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
        alerts_job,
        "interval",
        seconds=60,
        args=[session_factory, alerts],
        id="check-alerts",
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
    scheduler.add_job(
        screener_job,
        "cron",
        day_of_week="mon-fri",
        hour=17,
        minute=15,
        timezone="America/New_York",
        args=[screener],
        id="screener-nightly",
        coalesce=True,
    )
    scheduler.add_job(
        screener_job,
        "interval",
        hours=1,
        next_run_time=datetime.now(UTC),  # also once right away at startup
        args=[screener],
        kwargs={"only_if_stale": True},
        id="screener-catch-up",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    return scheduler
