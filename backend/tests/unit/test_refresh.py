from collections.abc import Callable

import pytest

from app.core.refresh import BackgroundRefresh


class Harness:
    def __init__(self) -> None:
        self.now = 0.0
        self.values = iter(range(1, 100))
        self.pending: list[Callable[[], None]] = []
        self.fail = False

    def fetch(self) -> int:
        if self.fail:
            raise RuntimeError("provider down")
        return next(self.values)

    def make(self) -> BackgroundRefresh[int]:
        return BackgroundRefresh(
            self.fetch, lambda: 10, clock=lambda: self.now, run_in_background=self.pending.append
        )


def test_first_call_fetches_and_later_calls_use_the_value() -> None:
    h = Harness()
    r = h.make()
    assert r.get() == (1, False)
    h.now = 5
    assert r.get() == (1, False)
    assert h.pending == []


def test_stale_value_is_served_while_one_refresh_runs() -> None:
    h = Harness()
    r = h.make()
    r.get()
    h.now = 11

    assert r.get() == (1, True)  # stale, refresh scheduled
    assert r.get() == (1, True)  # still refreshing; no second refresh
    assert len(h.pending) == 1

    h.pending.pop()()  # the background job finishes
    assert r.get() == (2, False)


def test_failed_refresh_keeps_the_old_value() -> None:
    h = Harness()
    r = h.make()
    r.get()
    h.now = 11
    r.get()
    h.fail = True
    h.pending.pop()()

    assert r.get()[0] == 1  # old value kept, a new refresh is scheduled
    assert len(h.pending) == 1


def test_first_fetch_failure_propagates() -> None:
    h = Harness()
    h.fail = True
    with pytest.raises(RuntimeError):
        h.make().get()
