"""The background worker: runs the scheduled jobs without the web API.

In Docker the API container sets ENABLE_JOBS=false and this process runs the
jobs instead (order matching, alerts, equity snapshots, screener rebuilds), so
slow jobs never compete with web requests. The API container applies database
migrations; the worker starts after it is healthy.

Run it with:  python -m app.worker
"""

import logging
import signal
import threading
from types import FrameType

from app.api.deps import (
    get_alert_service,
    get_performance_service,
    get_screener_service,
    get_trading_service,
)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import check_data_source, get_session_factory, seed
from app.jobs.scheduler import start_scheduler

logger = logging.getLogger("app.worker")


def run(stop: threading.Event | None = None) -> None:
    """Start the scheduler and block until `stop` is set (or SIGTERM/SIGINT arrives)."""
    configure_logging(get_settings().log_level, get_settings().log_format)
    stop = stop or threading.Event()
    with get_session_factory()() as db:
        check_data_source(db, get_settings().data_provider)
        seed(db)  # harmless if the API already did it
    scheduler = start_scheduler(
        get_session_factory(),
        get_trading_service,
        get_performance_service,
        get_screener_service,
        get_alert_service,
    )
    logger.info("Worker started with %d jobs", len(scheduler.get_jobs()))
    try:
        stop.wait()
    finally:
        scheduler.shutdown(wait=False)
        logger.info("Worker stopped")


def main() -> None:  # pragma: no cover - exercised by running the container
    stop = threading.Event()

    def handle(signum: int, _frame: FrameType | None) -> None:
        logger.info("Received signal %d, shutting down", signum)
        stop.set()

    signal.signal(signal.SIGTERM, handle)
    signal.signal(signal.SIGINT, handle)
    run(stop)


if __name__ == "__main__":  # pragma: no cover
    main()
