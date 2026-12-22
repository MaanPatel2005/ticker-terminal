"""A lock that works across processes when the database is Postgres.

Order fills, account resets, and equity snapshots must never overlap. In one
process a threading.Lock is enough. In Docker the API and the worker are
separate processes, so the lock also takes a Postgres *advisory lock*: a named
lock the database hands to one connection at a time. It is held on its own
connection, so it survives the commits the trading code makes inside the lock.
"""

import threading
from types import TracebackType

from sqlalchemy import Connection, Engine, text

# Any constant works; it just has to be the same number in every process.
TRADING_LOCK_KEY = 7_340_101


class ProcessLock:
    def __init__(self, engine: Engine | None = None, key: int = TRADING_LOCK_KEY) -> None:
        self._thread_lock = threading.Lock()
        self._engine = (
            engine if engine is not None and engine.dialect.name == "postgresql" else None
        )
        self._key = key
        self._connection: Connection | None = None

    @property
    def cross_process(self) -> bool:
        return self._engine is not None

    def __enter__(self) -> "ProcessLock":
        self._thread_lock.acquire()
        if self._engine is not None:
            try:
                connection = self._engine.connect()
                connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": self._key})
                self._connection = connection
            except BaseException:
                self._thread_lock.release()
                raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        connection, self._connection = self._connection, None
        try:
            if connection is not None:
                try:
                    connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": self._key})
                    connection.commit()
                finally:
                    connection.close()
        finally:
            self._thread_lock.release()
