"""Logging setup shared by the whole app."""

import logging


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )
    # httpx logs every request URL at INFO. The FRED API takes its key as a URL
    # parameter, so keep httpx quiet to make sure keys never reach the logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
