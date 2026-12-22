"""Named lists of symbols to keep an eye on."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Watchlist, WatchlistItem
from app.schemas.trading import WatchlistOut
from app.services.market_data import SymbolNotFound
from app.services.symbols import SymbolDirectory
from app.services.trading import NotFound, OrderRejected

MAX_LISTS = 20
MAX_ITEMS = 50


def to_out(w: Watchlist) -> WatchlistOut:
    return WatchlistOut(id=w.id, name=w.name, symbols=[i.symbol for i in w.items])


class WatchlistService:
    def __init__(self, symbols: SymbolDirectory) -> None:
        self._symbols = symbols

    @staticmethod
    def _get(db: Session, watchlist_id: int) -> Watchlist:
        watchlist = db.get(Watchlist, watchlist_id)
        if watchlist is None:
            raise NotFound(f"watchlist {watchlist_id} not found")
        return watchlist

    def all(self, db: Session) -> list[WatchlistOut]:
        return [to_out(w) for w in db.scalars(select(Watchlist).order_by(Watchlist.id)).all()]

    def create(self, db: Session, name: str) -> WatchlistOut:
        if len(self.all(db)) >= MAX_LISTS:
            raise OrderRejected(f"You can have at most {MAX_LISTS} watchlists")
        watchlist = Watchlist(name=name.strip())
        db.add(watchlist)
        db.commit()
        return to_out(watchlist)

    def rename(self, db: Session, watchlist_id: int, name: str) -> WatchlistOut:
        watchlist = self._get(db, watchlist_id)
        watchlist.name = name.strip()
        db.commit()
        return to_out(watchlist)

    def delete(self, db: Session, watchlist_id: int) -> None:
        db.delete(self._get(db, watchlist_id))
        db.commit()

    def add(self, db: Session, watchlist_id: int, symbol: str) -> WatchlistOut:
        watchlist = self._get(db, watchlist_id)
        info = self._symbols.get(symbol)
        if info is None:
            raise SymbolNotFound(symbol)
        if any(i.symbol == info.symbol for i in watchlist.items):
            return to_out(watchlist)  # already there: adding again is a no-op
        if len(watchlist.items) >= MAX_ITEMS:
            raise OrderRejected(f"A watchlist holds at most {MAX_ITEMS} symbols")
        watchlist.items.append(WatchlistItem(symbol=info.symbol))
        try:
            db.commit()
        except IntegrityError:  # added by a parallel request
            db.rollback()
        db.refresh(watchlist)
        return to_out(watchlist)

    def remove(self, db: Session, watchlist_id: int, symbol: str) -> WatchlistOut:
        watchlist = self._get(db, watchlist_id)
        canonical = SymbolDirectory.normalize(symbol)
        watchlist.items = [i for i in watchlist.items if i.symbol != canonical]
        db.commit()
        return to_out(watchlist)
