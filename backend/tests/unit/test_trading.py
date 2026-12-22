from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import TTLCache
from app.db.models import Order, Position, Transaction
from app.schemas.trading import OrderIn
from app.services.market_data import MarketDataService, SymbolNotFound
from app.services.trading import NotFound, OrderRejected, TradingService
from tests.fakes import (
    MARKET_CLOSED,
    MARKET_OPEN,
    Clock,
    FakeProvider,
    directory,
    memory_sessions,
)

D = Decimal


class Env:
    def __init__(self) -> None:
        self.provider = FakeProvider(price=100.0)
        self.clock = Clock()
        # No quote cache, so tests can change prices between calls.
        self.market = MarketDataService(
            [self.provider], directory(), TTLCache(max_entries=1), clock=self.clock
        )
        self.market._cache = _NoCache()  # type: ignore[assignment]
        self.trading = TradingService(self.market, clock=self.clock)
        self.db: Session = memory_sessions()()

    def order(self, side: str, qty: int, symbol: str = "AAPL") -> Order:
        return self.trading.place_order(self.db, OrderIn(symbol=symbol, side=side, quantity=qty))  # type: ignore[arg-type]

    @property
    def cash(self) -> Decimal:
        return self.trading.account(self.db).cash


class _NoCache:
    def get_or_fetch(self, key, ttl, fetch, *, fallback_on=(Exception,)):  # type: ignore[no-untyped-def]
        return fetch(), False


@pytest.fixture
def env() -> Env:
    return Env()


# ---------------------------------------------------------------- fills
def test_market_buy_fills_immediately_when_open(env: Env) -> None:
    order = env.order("buy", 10)

    assert order.status == "filled"
    assert order.fill_price == D("100.0000")
    assert order.commission == D("1.00")
    assert env.cash == D("98999.00")  # 100,000 - 10 x $100 - $1 commission
    position = env.db.scalar(select(Position))
    assert position is not None
    assert (position.symbol, position.quantity, position.cost_basis) == ("AAPL", 10, D("1000"))


def test_average_cost_across_buys(env: Env) -> None:
    env.order("buy", 10)
    env.provider.price = 130.0
    env.order("buy", 20)
    position = env.db.scalar(select(Position))
    assert position is not None
    assert position.quantity == 30
    assert position.cost_basis == D("3600")  # 10 x 100 + 20 x 130; average $120


def test_sell_realizes_profit_and_closes_position(env: Env) -> None:
    env.order("buy", 10)
    env.provider.price = 110.0
    env.order("sell", 10)

    assert env.db.scalar(select(Position)) is None
    sell = env.db.scalars(select(Transaction).order_by(Transaction.id)).all()[-1]
    assert sell.realized_pnl == D("99.00")  # (110 - 100) x 10 - $1 commission
    assert env.cash == D("100098.00")  # 98,999 + 1,100 - 1


def test_money_stays_exact(env: Env) -> None:
    env.provider.price = 0.1
    env.order("buy", 3)
    # 3 x $0.10 + $1.00 = $1.30 exactly; floats would give 1.3000000000000003
    assert env.cash == D("99998.70")


def test_buy_without_enough_cash_is_rejected(env: Env) -> None:
    with pytest.raises(OrderRejected, match="Not enough buying power"):
        env.order("buy", 1001)  # $100,100 + commission
    assert env.db.scalars(select(Order)).all() == []


def test_cannot_sell_more_than_owned(env: Env) -> None:
    env.order("buy", 5)
    with pytest.raises(OrderRejected, match="at most 5 shares"):
        env.order("sell", 6)


def test_unknown_symbol(env: Env) -> None:
    with pytest.raises(SymbolNotFound):
        env.order("buy", 1, symbol="ZZZZ")


def test_no_price_means_no_order(env: Env) -> None:
    env.provider.fail = True
    with pytest.raises(OrderRejected, match="No price"):
        env.order("buy", 1)


# ---------------------------------------------------------------- queued orders
def test_orders_queue_while_closed_and_fill_at_the_open(env: Env) -> None:
    env.clock.now = MARKET_CLOSED
    order = env.order("buy", 10)
    assert order.status == "pending"
    assert env.cash == D("100000")
    assert env.trading.process_pending(env.db) == 0  # still closed

    env.clock.now = MARKET_OPEN
    env.provider.price = 105.0
    assert env.trading.process_pending(env.db) == 1
    env.db.refresh(order)
    assert order.status == "filled"
    assert order.fill_price == D("105.0000")  # the price at the open, not when placed


def test_queued_buys_reserve_buying_power(env: Env) -> None:
    env.clock.now = MARKET_CLOSED
    env.order("buy", 900)  # reserves ~900 x $100 x 1.05
    with pytest.raises(OrderRejected, match="buying power"):
        env.order("buy", 100)
    portfolio = env.trading.portfolio(env.db)
    assert portfolio.buying_power < D("10000")


def test_queued_sells_count_against_shares(env: Env) -> None:
    env.order("buy", 10)
    env.clock.now = MARKET_CLOSED
    env.order("sell", 6)
    with pytest.raises(OrderRejected, match="at most 4"):
        env.order("sell", 5)


def test_fill_time_rejection_when_price_jumps(env: Env) -> None:
    env.clock.now = MARKET_CLOSED
    order = env.order("buy", 950)
    env.clock.now = MARKET_OPEN
    env.provider.price = 200.0  # now costs $190,000
    env.trading.process_pending(env.db)
    env.db.refresh(order)
    assert order.status == "rejected"
    assert "Not enough buying power" in (order.reject_reason or "")
    assert env.cash == D("100000")


def test_pending_orders_without_a_price_wait(env: Env) -> None:
    env.clock.now = MARKET_CLOSED
    order = env.order("buy", 1)
    env.clock.now = MARKET_OPEN
    env.provider.fail = True
    assert env.trading.process_pending(env.db) == 0
    env.db.refresh(order)
    assert order.status == "pending"


def test_cancel(env: Env) -> None:
    env.clock.now = MARKET_CLOSED
    order = env.order("buy", 1)
    assert env.trading.cancel(env.db, order.id).status == "cancelled"
    with pytest.raises(OrderRejected, match="Only pending"):
        env.trading.cancel(env.db, order.id)
    with pytest.raises(NotFound):
        env.trading.cancel(env.db, 999)


# ---------------------------------------------------------------- account
def test_reset_clears_everything(env: Env) -> None:
    env.order("buy", 10)
    env.trading.reset(env.db, D("25000"))
    account = env.trading.account(env.db)
    assert (account.cash, account.starting_cash) == (D("25000.00"), D("25000.00"))
    assert account.reset_at is not None
    assert env.db.scalars(select(Position)).all() == []
    assert env.db.scalars(select(Order)).all() == []
    assert env.db.scalars(select(Transaction)).all() == []


def test_commission_setting(env: Env) -> None:
    env.trading.update_commission(env.db, D("0"))
    env.order("buy", 10)
    assert env.cash == D("99000.00")


# ---------------------------------------------------------------- portfolio
def test_portfolio_values_positions(env: Env) -> None:
    env.order("buy", 10)
    env.provider.price = 120.0  # FakeProvider reports change = $1.00 per share today

    p = env.trading.portfolio(env.db)

    assert p.positions_value == D("1200.00")
    assert p.equity == D("100199.00")  # 98,999 cash + 1,200
    assert p.total_return == D("199.00")
    assert p.total_return_percent == D("0.20")
    # Bought today at $100, now $120: the account gained $200 minus the $1 commission today.
    assert p.day_change == D("199.00")
    pos = p.positions[0]
    assert pos.unrealized_pnl == D("200.00")
    assert pos.unrealized_pnl_percent == D("20.00")
    assert pos.name == "Apple Inc."


def test_portfolio_without_prices_values_at_cost(env: Env) -> None:
    env.order("buy", 10)
    env.provider.fail = True
    p = env.trading.portfolio(env.db)
    assert p.positions[0].price is None
    assert p.equity == D("99999.00")  # cash + cost basis


def test_realized_pnl_in_portfolio(env: Env) -> None:
    env.order("buy", 10)
    env.provider.price = 90.0
    env.order("sell", 4)
    assert env.trading.portfolio(env.db).realized_pnl == D("-41.00")  # (90-100) x 4 - 1


def test_account_must_exist() -> None:
    from tests.fakes import memory_sessions as fresh

    db = fresh()()
    db.execute(
        __import__("sqlalchemy").delete(__import__("app.db.models", fromlist=["Account"]).Account)
    )
    db.commit()
    with pytest.raises(NotFound):
        TradingService.account(db)
