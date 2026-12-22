import pytest

from app.core.cache import TTLCache


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class Boom(Exception):
    pass


@pytest.fixture
def clock() -> Clock:
    return Clock()


def test_returns_cached_value_within_ttl(clock: Clock) -> None:
    cache = TTLCache(clock=clock)
    calls = []

    def fetch() -> int:
        calls.append(1)
        return len(calls)

    assert cache.get_or_fetch("k", 10, fetch) == (1, False)
    clock.now = 9
    assert cache.get_or_fetch("k", 10, fetch) == (1, False)
    assert len(calls) == 1


def test_refetches_after_ttl(clock: Clock) -> None:
    cache = TTLCache(clock=clock)
    values = iter([1, 2])
    cache.get_or_fetch("k", 10, lambda: next(values))
    clock.now = 11

    assert cache.get_or_fetch("k", 10, lambda: next(values)) == (2, False)


def test_serves_stale_value_when_fetch_fails(clock: Clock) -> None:
    cache = TTLCache(clock=clock, max_stale_seconds=100)
    cache.get_or_fetch("k", 10, lambda: "old")
    clock.now = 50

    def failing() -> str:
        raise Boom()

    assert cache.get_or_fetch("k", 10, failing, fallback_on=(Boom,)) == ("old", True)


def test_raises_when_stale_value_is_too_old(clock: Clock) -> None:
    cache = TTLCache(clock=clock, max_stale_seconds=100)
    cache.get_or_fetch("k", 10, lambda: "old")
    clock.now = 101

    def failing() -> str:
        raise Boom()

    with pytest.raises(Boom):
        cache.get_or_fetch("k", 10, failing, fallback_on=(Boom,))


def test_raises_when_nothing_cached(clock: Clock) -> None:
    cache = TTLCache(clock=clock)

    def failing() -> str:
        raise Boom()

    with pytest.raises(Boom):
        cache.get_or_fetch("k", 10, failing, fallback_on=(Boom,))


def test_does_not_swallow_unlisted_exceptions(clock: Clock) -> None:
    cache = TTLCache(clock=clock)
    cache.get_or_fetch("k", 10, lambda: "old")
    clock.now = 20

    def failing() -> str:
        raise KeyError("bug")

    with pytest.raises(KeyError):
        cache.get_or_fetch("k", 10, failing, fallback_on=(Boom,))


def test_evicts_oldest_entries_beyond_max(clock: Clock) -> None:
    cache = TTLCache(clock=clock, max_entries=2)
    for key in ["a", "b", "c"]:
        cache.get_or_fetch(key, 10, lambda: 1)

    assert len(cache) == 2
    fetched = []
    cache.get_or_fetch("a", 10, lambda: fetched.append(1) or 1)
    assert fetched == [1]  # "a" was evicted, so it had to be fetched again
