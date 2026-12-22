import pytest

from app.services.market_data import SymbolNotFound
from app.services.trading import NotFound, OrderRejected
from app.services.watchlists import MAX_ITEMS, WatchlistService
from tests.fakes import directory, memory_sessions


@pytest.fixture
def svc() -> WatchlistService:
    return WatchlistService(directory())


def test_seeded_watchlist(svc: WatchlistService) -> None:
    db = memory_sessions()()
    lists = svc.all(db)
    assert [w.name for w in lists] == ["Watchlist"]
    assert lists[0].symbols == ["SPY", "AAPL", "MSFT"]


def test_create_add_remove_rename_delete(svc: WatchlistService) -> None:
    db = memory_sessions()()
    w = svc.create(db, "  Tech  ")
    assert w.name == "Tech"
    w = svc.add(db, w.id, "brk-b")
    w = svc.add(db, w.id, "BRK.B")  # duplicate: no-op
    w = svc.add(db, w.id, "aapl")
    assert w.symbols == ["BRK.B", "AAPL"]
    assert svc.remove(db, w.id, "brk-b").symbols == ["AAPL"]
    assert svc.rename(db, w.id, "Big tech").name == "Big tech"
    svc.delete(db, w.id)
    assert [x.name for x in svc.all(db)] == ["Watchlist"]


def test_errors(svc: WatchlistService) -> None:
    db = memory_sessions()()
    with pytest.raises(NotFound):
        svc.add(db, 999, "AAPL")
    with pytest.raises(SymbolNotFound):
        svc.add(db, 1, "ZZZZ")


def test_limits(svc: WatchlistService, monkeypatch: pytest.MonkeyPatch) -> None:
    db = memory_sessions()()
    monkeypatch.setattr("app.services.watchlists.MAX_LISTS", 1)
    with pytest.raises(OrderRejected, match="at most 1 watchlists"):
        svc.create(db, "Second")
    monkeypatch.setattr("app.services.watchlists.MAX_ITEMS", 3)
    with pytest.raises(OrderRejected, match="at most 3 symbols"):
        svc.add(db, 1, "AMZN")
    assert MAX_ITEMS == 50
