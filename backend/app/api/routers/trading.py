"""Paper account, orders, portfolio, and watchlist endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_performance_service, get_trading_service, get_watchlist_service
from app.db.models import Order, Transaction
from app.db.session import get_db
from app.schemas.trading import (
    AccountOut,
    AccountSettings,
    OrderIn,
    OrderOut,
    OrderStatus,
    PerformanceOut,
    PortfolioOut,
    ResetRequest,
    TransactionOut,
    WatchlistIn,
    WatchlistItemIn,
    WatchlistOut,
)
from app.services.performance import PerformanceService
from app.services.trading import TradingService
from app.services.watchlists import WatchlistService

router = APIRouter(tags=["paper trading"])
Db = Annotated[Session, Depends(get_db)]
Trading = Annotated[TradingService, Depends(get_trading_service)]
Watchlists = Annotated[WatchlistService, Depends(get_watchlist_service)]


@router.get("/account")
def get_account(db: Db, trading: Trading) -> AccountOut:
    return AccountOut.model_validate(trading.account(db))


@router.patch("/account/settings")
def update_settings(body: AccountSettings, db: Db, trading: Trading) -> AccountOut:
    return AccountOut.model_validate(trading.update_commission(db, body.commission))


@router.post("/account/reset")
def reset_account(body: ResetRequest, db: Db, trading: Trading) -> AccountOut:
    return AccountOut.model_validate(trading.reset(db, body.starting_cash))


@router.get("/portfolio")
def get_portfolio(db: Db, trading: Trading) -> PortfolioOut:
    return trading.portfolio(db)


@router.get("/performance")
def get_performance(
    db: Db, service: Annotated[PerformanceService, Depends(get_performance_service)]
) -> PerformanceOut:
    """Account return since the start (or last reset) next to SPY's return."""
    return service.performance(db)


@router.get("/orders")
def list_orders(
    db: Db,
    status: OrderStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[OrderOut]:
    query = select(Order).order_by(Order.id.desc()).limit(limit)
    if status:
        query = query.where(Order.status == status)
    return [OrderOut.model_validate(o) for o in db.scalars(query).all()]


@router.post("/orders", status_code=201)
def place_order(body: OrderIn, db: Db, trading: Trading) -> OrderOut:
    return OrderOut.model_validate(trading.place_order(db, body))


@router.delete("/orders/{order_id}")
def cancel_order(order_id: int, db: Db, trading: Trading) -> OrderOut:
    return OrderOut.model_validate(trading.cancel(db, order_id))


@router.get("/transactions")
def list_transactions(
    db: Db, limit: Annotated[int, Query(ge=1, le=500)] = 100
) -> list[TransactionOut]:
    rows = db.scalars(select(Transaction).order_by(Transaction.id.desc()).limit(limit)).all()
    return [TransactionOut.model_validate(t) for t in rows]


@router.get("/watchlists")
def list_watchlists(db: Db, service: Watchlists) -> list[WatchlistOut]:
    return service.all(db)


@router.post("/watchlists", status_code=201)
def create_watchlist(body: WatchlistIn, db: Db, service: Watchlists) -> WatchlistOut:
    return service.create(db, body.name)


@router.patch("/watchlists/{watchlist_id}")
def rename_watchlist(
    watchlist_id: int, body: WatchlistIn, db: Db, service: Watchlists
) -> WatchlistOut:
    return service.rename(db, watchlist_id, body.name)


@router.delete("/watchlists/{watchlist_id}", status_code=204)
def delete_watchlist(watchlist_id: int, db: Db, service: Watchlists) -> None:
    service.delete(db, watchlist_id)


@router.post("/watchlists/{watchlist_id}/items")
def add_to_watchlist(
    watchlist_id: int, body: WatchlistItemIn, db: Db, service: Watchlists
) -> WatchlistOut:
    return service.add(db, watchlist_id, body.symbol)


@router.delete("/watchlists/{watchlist_id}/items/{symbol}")
def remove_from_watchlist(
    watchlist_id: int, symbol: str, db: Db, service: Watchlists
) -> WatchlistOut:
    return service.remove(db, watchlist_id, symbol)
