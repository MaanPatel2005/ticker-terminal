"""The paper-trading engine.

Rules (see PLAN.md 6.7):
- Market orders fill at the latest delayed price while the market is open.
- Outside regular hours they are queued and filled at the next open by a
  background job (app/jobs/orders.py), like a real broker.
- A flat commission (default $1.00) is charged per filled order.
- Buys need enough cash. Queued buys reserve an estimate of their cost, so
  you cannot queue more than you could pay for.
- No short selling yet (Phase 4b): you can only sell shares you own.

Cash, position, order, and transaction changes for one fill happen in a single
database transaction, so they either all happen or none do.
"""

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Account, Order, Position, Transaction
from app.providers.base import ProviderError
from app.schemas.trading import OrderIn, PortfolioOut, PositionOut
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.market_hours import market_status

logger = logging.getLogger(__name__)

CENT = Decimal("0.01")
# Queued buys reserve their estimated cost plus this cushion for price moves.
RESERVE_BUFFER = Decimal("1.05")


class OrderRejected(Exception):
    """The order cannot be accepted, e.g. not enough cash or shares."""


class NotFound(Exception):
    pass


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def to_decimal(value: float) -> Decimal:
    """Prices arrive as floats from providers; keep 4 decimals (sub-penny quotes exist)."""
    return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


class TradingService:
    def __init__(
        self,
        market: MarketDataService,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._market = market
        self._clock = clock
        # The order job and API requests can fill orders at the same time;
        # one lock keeps fills strictly one after another.
        self._lock = threading.Lock()

    # ---- account ------------------------------------------------------
    @staticmethod
    def account(db: Session) -> Account:
        account = db.get(Account, 1)
        if account is None:
            raise NotFound("account not initialized")
        return account

    def update_commission(self, db: Session, commission: Decimal) -> Account:
        account = self.account(db)
        account.commission = money(commission)
        db.commit()
        return account

    def reset(self, db: Session, starting_cash: Decimal) -> Account:
        """Start over: remove positions, orders, and history; restore cash."""
        with self._lock:
            db.execute(delete(Transaction))
            db.execute(delete(Order))
            db.execute(delete(Position))
            account = self.account(db)
            account.cash = account.starting_cash = money(starting_cash)
            account.reset_at = self._clock()
            db.commit()
            return account

    # ---- orders -------------------------------------------------------
    def place_order(self, db: Session, request: OrderIn) -> Order:
        symbol = self._market.resolve(request.symbol)  # raises SymbolNotFound
        with self._lock:
            price = self._price(symbol)
            account = self.account(db)
            if request.side == "buy":
                estimate = price * request.quantity + account.commission
                available = account.cash - self._reserved_cash(db)
                if estimate > available:
                    raise OrderRejected(
                        f"Not enough buying power: about ${money(estimate):,} needed, "
                        f"${money(available):,} available"
                    )
            else:
                sellable = self._held(db, symbol) - self._pending_sells(db, symbol)
                if request.quantity > sellable:
                    raise OrderRejected(
                        f"You can sell at most {sellable} shares of {symbol}. "
                        "Short selling arrives in Phase 4b."
                    )

            order = Order(
                symbol=symbol,
                side=request.side,
                type=request.type,
                quantity=request.quantity,
                status="pending",
                created_at=self._clock(),
            )
            db.add(order)
            db.flush()
            if market_status(self._clock()).is_open:
                self._fill(db, order, price)
            db.commit()
            return order

    def cancel(self, db: Session, order_id: int) -> Order:
        with self._lock:
            order = db.get(Order, order_id)
            if order is None:
                raise NotFound(f"order {order_id} not found")
            if order.status != "pending":
                raise OrderRejected(
                    f"Only pending orders can be cancelled (this one is {order.status})"
                )
            order.status = "cancelled"
            db.commit()
            return order

    def process_pending(self, db: Session) -> int:
        """Fill queued orders, oldest first, if the market is open. Returns fills made."""
        if not market_status(self._clock()).is_open:
            return 0
        filled = 0
        with self._lock:
            pending = db.scalars(
                select(Order).where(Order.status == "pending").order_by(Order.id)
            ).all()
            for order in pending:
                try:
                    price = self._price(order.symbol)
                except OrderRejected:
                    continue  # no fresh price yet; try again on the next run
                self._fill(db, order, price)
                db.commit()
                filled += order.status == "filled"
        return filled

    # ---- portfolio ----------------------------------------------------
    def portfolio(self, db: Session) -> PortfolioOut:
        account = self.account(db)
        positions = db.scalars(select(Position).order_by(Position.symbol)).all()
        quotes = {q.symbol: q for q in self._market.quotes([p.symbol for p in positions])}

        rows: list[PositionOut] = []
        positions_value = Decimal(0)
        day_change = Decimal(0)
        for p in positions:
            cost_basis = money(p.avg_cost * p.quantity)
            quote = quotes.get(p.symbol)
            if quote is None:
                # No price: value the position at cost so equity stays sensible.
                positions_value += cost_basis
                rows.append(
                    PositionOut(
                        symbol=p.symbol,
                        name=None,
                        quantity=p.quantity,
                        avg_cost=p.avg_cost,
                        cost_basis=cost_basis,
                        price=None,
                        market_value=None,
                        unrealized_pnl=None,
                        unrealized_pnl_percent=None,
                        day_change=None,
                        day_change_percent=None,
                    )
                )
                continue
            price = to_decimal(quote.price)
            value = money(price * p.quantity)
            pnl = value - cost_basis
            change = money(to_decimal(quote.change) * p.quantity)
            positions_value += value
            day_change += change
            rows.append(
                PositionOut(
                    symbol=p.symbol,
                    name=quote.name,
                    quantity=p.quantity,
                    avg_cost=p.avg_cost,
                    cost_basis=cost_basis,
                    price=price,
                    market_value=value,
                    unrealized_pnl=pnl,
                    unrealized_pnl_percent=money(pnl / cost_basis * 100) if cost_basis else None,
                    day_change=change,
                    day_change_percent=money(to_decimal(quote.change_percent)),
                )
            )

        equity = account.cash + positions_value
        total_return = money(equity - account.starting_cash)
        # Summed in Python: money is stored as exact decimal strings on SQLite.
        realized_pnl = sum(
            (t for t in db.scalars(select(Transaction.realized_pnl)).all() if t is not None),
            Decimal(0),
        )
        return PortfolioOut(
            cash=account.cash,
            starting_cash=account.starting_cash,
            positions_value=money(positions_value),
            equity=money(equity),
            total_return=total_return,
            total_return_percent=money(total_return / account.starting_cash * 100),
            day_change=money(day_change),
            realized_pnl=money(realized_pnl),
            buying_power=money(account.cash - self._reserved_cash(db)),
            positions=rows,
            prices_as_of=max((q.as_of for q in quotes.values()), default=None),
        )

    # ---- internals ----------------------------------------------------
    def _price(self, symbol: str) -> Decimal:
        try:
            quote = self._market.quote(symbol)
        except (ProviderError, SymbolNotFound) as exc:
            raise OrderRejected(f"No price available for {symbol} right now") from exc
        if quote.stale:
            raise OrderRejected(f"The price for {symbol} is out of date right now")
        return to_decimal(quote.price)

    @staticmethod
    def _held(db: Session, symbol: str) -> int:
        position = db.scalar(select(Position).where(Position.symbol == symbol))
        return position.quantity if position else 0

    @staticmethod
    def _pending_sells(db: Session, symbol: str) -> int:
        total = db.scalar(
            select(func.coalesce(func.sum(Order.quantity), 0)).where(
                Order.status == "pending", Order.side == "sell", Order.symbol == symbol
            )
        )
        return int(total or 0)

    def _reserved_cash(self, db: Session) -> Decimal:
        """Estimated cost of queued buys, so buying power is not double-spent."""
        pending = db.scalars(
            select(Order).where(Order.status == "pending", Order.side == "buy")
        ).all()
        if not pending:
            return Decimal(0)
        commission = self.account(db).commission
        reserved = Decimal(0)
        for order in pending:
            try:
                price = to_decimal(self._market.quote(order.symbol).price)
            except (ProviderError, SymbolNotFound):
                continue
            reserved += price * order.quantity * RESERVE_BUFFER + commission
        return money(reserved)

    def _fill(self, db: Session, order: Order, price: Decimal) -> None:
        """Execute one order at `price`. Caller commits. Rejects instead of overdrawing."""
        account = self.account(db)
        commission = account.commission
        position = db.scalar(select(Position).where(Position.symbol == order.symbol))
        realized: Decimal | None = None

        if order.side == "buy":
            cost = money(price * order.quantity + commission)
            # Other queued buys must not count against this one's own reservation.
            if cost > account.cash:
                self._reject(order, f"Not enough cash at fill time (${cost:,} needed)")
                return
            account.cash -= cost
            if position is None:
                db.add(Position(symbol=order.symbol, quantity=order.quantity, avg_cost=price))
            else:
                total = position.avg_cost * position.quantity + price * order.quantity
                position.quantity += order.quantity
                position.avg_cost = (total / position.quantity).quantize(Decimal("0.0001"))
        else:
            if position is None or position.quantity < order.quantity:
                self._reject(order, "Not enough shares at fill time")
                return
            proceeds = money(price * order.quantity - commission)
            realized = money((price - position.avg_cost) * order.quantity - commission)
            account.cash += proceeds
            position.quantity -= order.quantity
            if position.quantity == 0:
                db.delete(position)

        order.status = "filled"
        order.fill_price = price
        order.commission = commission
        order.filled_at = self._clock()
        db.add(
            Transaction(
                order_id=order.id,
                symbol=order.symbol,
                side=order.side,
                quantity=order.quantity,
                price=price,
                commission=commission,
                realized_pnl=realized,
                cash_after=account.cash,
                executed_at=order.filled_at,
            )
        )

    @staticmethod
    def _reject(order: Order, reason: str) -> None:
        order.status = "rejected"
        order.reject_reason = reason
