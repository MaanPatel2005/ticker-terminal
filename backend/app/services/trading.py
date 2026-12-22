"""The paper-trading engine.

Order sides
- buy: open or add to a long position     - sell: reduce a long position
- short: open or add to a short position  - cover: buy back shares you are short

Order types
- market: fill at the latest delayed price
- limit: buy/cover only at or below the limit; sell/short only at or above it
- stop: once the price crosses the stop (up for buy/cover, down for sell/short)
  the order becomes a market order. A sell stop is a "stop-loss"

Time in force: "day" orders expire at the close of the session they were placed
for; "gtc" (good 'til cancelled) orders wait until they fill or are cancelled.

Rules (PLAN.md 6.7)
- Fills only happen during regular hours, using a quote from the current
  session. Until one is available, orders wait (no fills at yesterday's close).
- A flat commission (default $1.00) is charged per filled order.
- Shorting requires collateral: cash must stay at least 150% of the market value
  of all short positions (the Reg T initial margin requirement), so you need
  your own cash worth 50% of what you short.
- Buying power = cash - short collateral - cash reserved for waiting orders.
  An order that will wait must fit within buying power at the same reservation
  the account then holds for it, so buying power never goes negative on its own.
- A fill never leaves cash below zero.

Cash, position, order and transaction changes for one fill happen in a single
database transaction behind a lock shared with the background job.
"""

import logging
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.events import EventBus
from app.core.locks import ProcessLock
from app.db.models import Account, EquitySnapshot, Order, Position, Transaction
from app.providers.base import ProviderError
from app.schemas.market import Quote
from app.schemas.trading import OrderIn, PortfolioOut, PositionOut
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.market_hours import current_session_open, order_session
from app.services.ranges import MARKET_TZ

logger = logging.getLogger(__name__)

CENT = Decimal("0.01")
BASIS = Decimal("0.0001")
# Waiting market/stop orders reserve their estimated cost plus this cushion.
RESERVE_BUFFER = Decimal("1.05")
# Cash must stay at least 150% of short market value (Reg T initial margin).
SHORT_COLLATERAL = Decimal("1.5")

OPENS = {"buy": 1, "sell": -1, "short": -1, "cover": 1}  # effect on share quantity
PAYS = {"buy", "cover"}  # sides that spend cash


class OrderRejected(Exception):
    """The order cannot be accepted, e.g. not enough cash or shares."""


class NotFound(Exception):
    pass


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def to_decimal(value: float) -> Decimal:
    """Prices arrive as floats from providers; keep 4 decimals (sub-penny quotes exist)."""
    return Decimal(str(value)).quantize(BASIS, rounding=ROUND_HALF_UP)


def cash_delta(side: str, quantity: int, price: Decimal, commission: Decimal) -> Decimal:
    """How a fill changes cash: buys and covers spend, sells and shorts receive."""
    gross = price * quantity
    return money(-(gross + commission) if side in PAYS else gross - commission)


def should_fill(order: Order, price: Decimal) -> bool:
    """Whether `price` satisfies the order's conditions right now."""
    buying = order.side in PAYS
    if order.type == "market":
        return True
    if order.type == "limit":
        assert order.limit_price is not None
        return price <= order.limit_price if buying else price >= order.limit_price
    assert order.stop_price is not None
    if order.triggered_at is not None:
        return True
    return price >= order.stop_price if buying else price <= order.stop_price


class TradingService:
    def __init__(
        self,
        market: MarketDataService,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        lock: ProcessLock | None = None,
        events: EventBus | None = None,
    ) -> None:
        self._market = market
        self._clock = clock
        self._events = events
        # Cross-process on Postgres (API and worker), a plain thread lock otherwise.
        self._lock = lock or ProcessLock()

    def _changed(self) -> None:
        """Tell open browsers the account changed (fills, resets), after the commit."""
        if self._events is not None:
            self._events.publish({"type": "account_changed"})

    @property
    def lock(self) -> ProcessLock:
        """Held while account state changes (fills, resets). Snapshots publish under it too."""
        return self._lock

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
        """Start over: remove positions, orders, history, and snapshots; restore cash."""
        with self._lock:
            db.execute(delete(Transaction))
            db.execute(delete(EquitySnapshot))
            db.execute(delete(Order))
            db.execute(delete(Position))
            account = self.account(db)
            account.cash = account.starting_cash = money(starting_cash)
            account.reset_at = self._clock()
            db.commit()
        self._changed()
        return account

    # ---- orders -------------------------------------------------------
    def place_order(self, db: Session, request: OrderIn) -> Order:
        symbol = self._market.resolve(request.symbol)  # raises SymbolNotFound
        with self._lock:
            now = self._clock()
            last = self._last_price(symbol)  # for estimates; raises OrderRejected
            self._check_side(db, symbol, request.side, request.quantity)

            tif = "day" if request.type == "market" else request.time_in_force
            session = order_session(now)
            order = Order(
                symbol=symbol,
                side=request.side,
                type=request.type,
                quantity=request.quantity,
                limit_price=request.limit_price,
                stop_price=request.stop_price,
                time_in_force=tif,
                status="pending",
                created_at=now,
                expires_at=session.close if tif == "day" and session else None,
            )

            price = self._execution_price(symbol, now)
            if price is not None and should_fill(order, price):
                problem = self._funds_problem(db, order, price)
                if problem:
                    raise OrderRejected(problem)
                db.add(order)
                db.flush()
                self._fill(db, order, price)
            else:
                reserve = self._reservation(order, last, self.account(db).commission)
                available = self.buying_power(db)
                # Orders that hold no cash (sales, covers paid for by released
                # collateral) only need their share checks and the fill-time cash check.
                if reserve > 0 and reserve > available:
                    raise OrderRejected(
                        f"Not enough buying power: about ${money(reserve):,} needed while "
                        f"this order waits, ${money(available):,} available"
                    )
                db.add(order)
            db.commit()
        self._changed()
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
        """Expire old day orders, then fill waiting orders whose conditions are met.

        Runs every minute from the background job. Returns the number of fills.
        """
        filled = 0
        with self._lock:
            now = self._clock()
            pending = db.scalars(
                select(Order).where(Order.status == "pending").order_by(Order.id)
            ).all()
            for order in pending:
                if order.expires_at is not None and now >= order.expires_at:
                    order.status = "expired"
                    db.commit()
                    continue
                price = self._execution_price(order.symbol, now)
                if price is None:
                    continue  # closed, or no quote from this session yet
                if (
                    order.type == "stop"
                    and order.triggered_at is None
                    and should_fill(order, price)
                ):
                    order.triggered_at = now
                if not should_fill(order, price):
                    continue
                self._fill(db, order, price)
                db.commit()
                filled += order.status == "filled"
        if filled:
            self._changed()
        return filled

    # ---- portfolio ----------------------------------------------------
    def buying_power(self, db: Session, quotes: dict[str, Quote] | None = None) -> Decimal:
        account = self.account(db)
        prices = self._prices(quotes)
        return money(account.cash - self._collateral(db, prices) - self._reserved(db, prices))

    def portfolio(self, db: Session) -> PortfolioOut:
        account = self.account(db)
        positions = db.scalars(select(Position).order_by(Position.symbol)).all()
        today = self._todays_transactions(db)
        symbols = sorted({p.symbol for p in positions} | {t.symbol for t in today})
        quotes = {q.symbol: q for q in self._market.quotes(symbols)}

        # How each symbol changed today: its value now, minus its value at the
        # previous close, plus the cash today's trades in it brought in or spent.
        flows: dict[str, Decimal] = defaultdict(Decimal)
        opening_qty: dict[str, int] = defaultdict(int)
        for p in positions:
            opening_qty[p.symbol] += p.quantity
        for t in today:
            flows[t.symbol] += cash_delta(t.side, t.quantity, t.price, t.commission)
            opening_qty[t.symbol] -= OPENS[t.side] * t.quantity

        day_change = Decimal(0)
        day_known = True
        day_by_symbol: dict[str, Decimal | None] = {}
        for sym in symbols:
            quote = quotes.get(sym)
            held = next((p.quantity for p in positions if p.symbol == sym), 0)
            if quote is None or (opening_qty[sym] and quote.previous_close is None):
                day_by_symbol[sym] = None
                day_known = False
                continue
            now_value = to_decimal(quote.price) * held
            open_value = to_decimal(quote.previous_close or 0) * opening_qty[sym]
            change = money(now_value - open_value + flows[sym])
            day_by_symbol[sym] = change
            day_change += change

        rows: list[PositionOut] = []
        positions_value = Decimal(0)
        for p in positions:
            shares = abs(p.quantity)
            avg = (p.cost_basis / shares).quantize(BASIS)
            quote = quotes.get(p.symbol)
            side: Literal["long", "short"] = "long" if p.quantity > 0 else "short"
            if quote is None:
                # No price: value at cost so equity stays sensible.
                positions_value += p.cost_basis if p.quantity > 0 else -p.cost_basis
                rows.append(
                    PositionOut(
                        symbol=p.symbol,
                        name=None,
                        side=side,
                        quantity=p.quantity,
                        avg_cost=avg,
                        cost_basis=money(p.cost_basis),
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
            value = money(price * p.quantity)  # negative for shorts
            positions_value += value
            pnl = money(value - p.cost_basis) if p.quantity > 0 else money(p.cost_basis + value)
            day = day_by_symbol.get(p.symbol)
            open_value = abs(to_decimal(quote.previous_close or 0) * opening_qty[p.symbol])
            rows.append(
                PositionOut(
                    symbol=p.symbol,
                    name=quote.name,
                    side=side,
                    quantity=p.quantity,
                    avg_cost=avg,
                    cost_basis=money(p.cost_basis),
                    price=price,
                    market_value=value,
                    unrealized_pnl=pnl,
                    unrealized_pnl_percent=money(pnl / p.cost_basis * 100)
                    if p.cost_basis
                    else None,
                    day_change=day,
                    day_change_percent=money(day / open_value * 100)
                    if day is not None and open_value
                    else None,
                )
            )

        equity = account.cash + positions_value
        total_return = money(equity - account.starting_cash)
        realized_pnl = sum(
            (t for t in db.scalars(select(Transaction.realized_pnl)).all() if t is not None),
            Decimal(0),
        )
        prices = self._prices(quotes)
        return PortfolioOut(
            cash=money(account.cash),
            starting_cash=account.starting_cash,
            positions_value=money(positions_value),
            equity=money(equity),
            total_return=total_return,
            total_return_percent=money(total_return / account.starting_cash * 100),
            day_change=money(day_change),
            day_change_complete=day_known,
            realized_pnl=money(realized_pnl),
            short_collateral=money(self._collateral(db, prices)),
            buying_power=money(
                account.cash - self._collateral(db, prices) - self._reserved(db, prices)
            ),
            positions=rows,
            prices_as_of=max((q.as_of for q in quotes.values()), default=None),
        )

    # ---- prices -------------------------------------------------------
    def _last_price(self, symbol: str) -> Decimal:
        """Latest known price, used for estimates and reservations."""
        try:
            quote = self._market.quote(symbol)
        except (ProviderError, SymbolNotFound) as exc:
            raise OrderRejected(f"No price available for {symbol} right now") from exc
        if quote.stale:
            raise OrderRejected(f"The price for {symbol} is out of date right now")
        return to_decimal(quote.price)

    def _execution_price(self, symbol: str, now: datetime) -> Decimal | None:
        """A price an order may fill at: only during regular hours, and only from a
        quote that traded in the current session (never yesterday's close)."""
        session_open = current_session_open(now)
        if session_open is None:
            return None
        try:
            quote = self._market.quote(symbol)
        except (ProviderError, SymbolNotFound):
            return None
        # Only a quote with a known trade time from this session counts. A quote
        # without one may still be yesterday's close (as_of is then fetch time).
        if quote.stale or quote.traded_at is None or quote.traded_at < session_open:
            return None
        return to_decimal(quote.price)

    def _prices(self, quotes: dict[str, Quote] | None) -> Callable[[str], Decimal | None]:
        def price(symbol: str) -> Decimal | None:
            if quotes and symbol in quotes:
                return to_decimal(quotes[symbol].price)
            try:
                return to_decimal(self._market.quote(symbol).price)
            except (ProviderError, SymbolNotFound):
                return None

        return price

    # ---- funds --------------------------------------------------------
    @staticmethod
    def _reservation(order: Order, last: Decimal, commission: Decimal) -> Decimal:
        """Cash an order holds while it waits. Shorts hold the extra 50% margin."""
        reference = {
            "market": last,
            "limit": order.limit_price or last,
            "stop": max(order.stop_price or last, last),
        }[order.type]
        if order.side == "sell":
            return Decimal(0)
        if order.side == "short":
            # Short proceeds arrive with the fill; the margin on top is what waits.
            reference = max(reference, last)
            return (SHORT_COLLATERAL - 1) * reference * order.quantity * RESERVE_BUFFER + commission
        buffer = Decimal(1) if order.type == "limit" else RESERVE_BUFFER
        cost = reference * order.quantity * buffer + commission
        if order.side == "cover":
            # Covering releases the collateral held for those shares, which
            # buying power already excludes, so only the shortfall is reserved.
            released = SHORT_COLLATERAL * last * order.quantity
            return max(cost - released, Decimal(0))
        return cost

    def _reserved(self, db: Session, price: Callable[[str], Decimal | None]) -> Decimal:
        commission = self.account(db).commission
        reserved = Decimal(0)
        for order in db.scalars(select(Order).where(Order.status == "pending")).all():
            last = price(order.symbol)
            if last is not None:
                reserved += self._reservation(order, last, commission)
        return money(reserved)

    @staticmethod
    def _collateral(db: Session, price: Callable[[str], Decimal | None]) -> Decimal:
        total = Decimal(0)
        for p in db.scalars(select(Position).where(Position.quantity < 0)).all():
            last = price(p.symbol)
            # Without a price, fall back to the proceeds received.
            value = last * -p.quantity if last is not None else p.cost_basis
            total += value
        return money(SHORT_COLLATERAL * total)

    def _funds_problem(self, db: Session, order: Order, price: Decimal) -> str | None:
        """Why this fill can't happen at `price`, or None if it can."""
        account = self.account(db)
        commission = account.commission
        delta = cash_delta(order.side, order.quantity, price, commission)
        prices = self._prices(None)
        others = self._reserved_excluding(db, order, prices)
        if order.side == "buy":
            available = account.cash - self._collateral(db, prices) - others
            if -delta > available:
                return (
                    f"Not enough buying power: ${-delta:,} needed, ${money(available):,} available"
                )
        elif order.side == "short":
            collateral_after = (
                self._collateral(db, prices) + SHORT_COLLATERAL * price * order.quantity
            )
            if account.cash + delta - collateral_after - others < 0:
                return (
                    "Not enough cash to short: cash must stay at least 150% of the value of "
                    "your short positions"
                )
        elif account.cash + delta < 0:
            what = "the commission" if order.side == "sell" else "buying the shares back"
            return (
                f"Not enough cash for {what}: ${-delta:,} needed, "
                f"${money(account.cash):,} available"
            )
        return None

    def _reserved_excluding(
        self, db: Session, order: Order, price: Callable[[str], Decimal | None]
    ) -> Decimal:
        total = self._reserved(db, price)
        if order.id is not None and order.status == "pending":
            last = price(order.symbol)
            if last is not None:
                total -= self._reservation(order, last, self.account(db).commission)
        return max(total, Decimal(0))

    # ---- side checks --------------------------------------------------
    def _check_side(self, db: Session, symbol: str, side: str, quantity: int) -> None:
        held = self._held(db, symbol)
        if side == "buy" and held < 0:
            raise OrderRejected(
                f"You are short {-held} shares of {symbol}. Use Cover to buy them back first"
            )
        if side == "short" and held > 0:
            raise OrderRejected(f"Sell your {held} shares of {symbol} before shorting it")
        if side == "sell":
            sellable = max(held, 0) - self._pending(db, symbol, "sell")
            if quantity > sellable:
                raise OrderRejected(f"You can sell at most {sellable} shares of {symbol}")
        if side == "cover":
            coverable = max(-held, 0) - self._pending(db, symbol, "cover")
            if quantity > coverable:
                raise OrderRejected(f"You can cover at most {coverable} shares of {symbol}")

    @staticmethod
    def _held(db: Session, symbol: str) -> int:
        position = db.scalar(select(Position).where(Position.symbol == symbol))
        return position.quantity if position else 0

    @staticmethod
    def _pending(db: Session, symbol: str, side: str) -> int:
        total = db.scalar(
            select(func.coalesce(func.sum(Order.quantity), 0)).where(
                Order.status == "pending", Order.side == side, Order.symbol == symbol
            )
        )
        return int(total or 0)

    def _todays_transactions(self, db: Session) -> Iterable[Transaction]:
        local = self._clock().astimezone(MARKET_TZ)
        midnight = datetime.combine(local.date(), time.min, tzinfo=MARKET_TZ)
        return db.scalars(select(Transaction).where(Transaction.executed_at >= midnight)).all()

    # ---- fills --------------------------------------------------------
    def _fill(self, db: Session, order: Order, price: Decimal) -> None:
        """Execute one order at `price`. Caller commits. Rejects instead of overdrawing."""
        problem = self._funds_problem(db, order, price)
        if problem is None:
            held = self._held(db, order.symbol)
            if order.side == "sell" and held < order.quantity:
                problem = "Not enough shares at fill time"
            if order.side == "cover" and -held < order.quantity:
                problem = "Not enough short shares to cover at fill time"
            # A waiting buy can be overtaken by a short (or the other way round).
            # Filling it would mix a long and a short in one position.
            if order.side == "buy" and held < 0:
                problem = f"You are now short {order.symbol}; cover it before buying"
            if order.side == "short" and held > 0:
                problem = f"You now own {order.symbol}; sell it before shorting"
        if problem:
            order.status = "rejected"
            order.reject_reason = problem
            return

        account = self.account(db)
        commission = account.commission
        q = order.quantity
        gross = price * q
        position = db.scalar(select(Position).where(Position.symbol == order.symbol))
        realized: Decimal | None = None

        if order.side in ("buy", "short"):
            sign = 1 if order.side == "buy" else -1
            if position is None:
                db.add(Position(symbol=order.symbol, quantity=sign * q, cost_basis=gross))
            else:
                position.quantity += sign * q
                position.cost_basis += gross
        else:
            assert position is not None
            shares = abs(position.quantity)
            # The closed shares take their share of the basis; closing everything
            # takes all of it, so no rounding remainder is ever lost.
            allocated = (
                position.cost_basis
                if q == shares
                else (position.cost_basis * q / shares).quantize(BASIS)
            )
            if order.side == "sell":
                realized = money(gross - allocated - commission)
                position.quantity -= q
            else:
                realized = money(allocated - gross - commission)
                position.quantity += q
            position.cost_basis -= allocated
            if position.quantity == 0:
                db.delete(position)

        account.cash += cash_delta(order.side, q, price, commission)
        now = self._clock()
        order.status = "filled"
        order.fill_price = price
        order.commission = commission
        order.filled_at = now
        db.add(
            Transaction(
                order_id=order.id,
                symbol=order.symbol,
                side=order.side,
                quantity=q,
                price=price,
                commission=commission,
                realized_pnl=realized,
                cash_after=account.cash,
                executed_at=now,
            )
        )
