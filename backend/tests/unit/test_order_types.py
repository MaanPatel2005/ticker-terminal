"""Phase 4b order types, short selling, and fixes from the review of PR #7."""

from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.db.models import Order, Position, Transaction, Watchlist
from app.db.session import seed
from app.schemas.trading import OrderIn, OrderOut
from app.services.trading import OrderRejected
from tests.fakes import FIXED_NOW, MARKET_CLOSED, MARKET_OPEN
from tests.unit.test_trading import Env

D = Decimal


def place(env: Env, side: str, qty: int, **kw: object) -> Order:
    return env.trading.place_order(
        env.db,
        OrderIn(symbol=kw.pop("symbol", "AAPL"), side=side, quantity=qty, **kw),  # type: ignore[arg-type]
    )


@pytest.fixture
def env() -> Env:
    return Env()


# ================================================================ limit orders
def test_limit_buy_below_the_market_waits_then_fills_at_market(env: Env) -> None:
    order = place(env, "buy", 10, type="limit", limit_price=D("95"), time_in_force="gtc")
    assert order.status == "pending"

    env.provider.price = 96.0
    env.trading.process_pending(env.db)
    assert order.status == "pending"  # still above the limit

    env.provider.price = 94.5
    env.trading.process_pending(env.db)
    env.db.refresh(order)
    assert order.status == "filled"
    assert order.fill_price == D("94.5000")  # the market price, which is better than the limit


def test_marketable_limit_fills_immediately(env: Env) -> None:
    order = place(env, "buy", 1, type="limit", limit_price=D("101"))
    assert order.status == "filled"
    assert order.fill_price == D("100.0000")


def test_limit_sell_waits_for_its_price(env: Env) -> None:
    place(env, "buy", 10)
    order = place(env, "sell", 10, type="limit", limit_price=D("110"))
    assert order.status == "pending"
    env.provider.price = 111.0
    env.trading.process_pending(env.db)
    env.db.refresh(order)
    assert (order.status, order.fill_price) == ("filled", D("111.0000"))


def test_limit_buy_reserves_the_limit_price_without_a_cushion(env: Env) -> None:
    place(env, "buy", 100, type="limit", limit_price=D("90"))
    # $100,000 - 100 x $90 - $1 commission
    assert env.trading.buying_power(env.db) == D("90999.00")


# ================================================================ stop orders
def test_stop_loss_triggers_on_a_drop_and_fills_at_market(env: Env) -> None:
    place(env, "buy", 10)
    stop = place(env, "sell", 10, type="stop", stop_price=D("95"), time_in_force="gtc")
    assert stop.status == "pending"

    env.provider.price = 96.0
    env.trading.process_pending(env.db)
    assert stop.triggered_at is None

    env.provider.price = 93.0  # gapped below the stop: fills at the market, not at $95
    env.trading.process_pending(env.db)
    env.db.refresh(stop)
    assert stop.status == "filled"
    assert stop.triggered_at is not None
    assert stop.fill_price == D("93.0000")


def test_buy_stop_triggers_on_a_rise(env: Env) -> None:
    order = place(env, "buy", 1, type="stop", stop_price=D("105"))
    env.provider.price = 106.0
    env.trading.process_pending(env.db)
    env.db.refresh(order)
    assert order.status == "filled"


# ================================================================ time in force
def test_day_orders_expire_at_the_close_and_gtc_orders_do_not(env: Env) -> None:
    day = place(env, "buy", 1, type="limit", limit_price=D("50"))
    gtc = place(env, "buy", 1, type="limit", limit_price=D("50"), time_in_force="gtc")
    assert day.expires_at is not None and day.expires_at.hour == 20  # 4 PM ET = 20:00 UTC
    assert gtc.expires_at is None

    env.clock.now = FIXED_NOW + timedelta(hours=5)  # after the close
    env.trading.process_pending(env.db)
    env.db.refresh(day)
    env.db.refresh(gtc)
    assert day.status == "expired"
    assert gtc.status == "pending"


def test_market_orders_are_always_day_orders(env: Env) -> None:
    env.clock.now = MARKET_CLOSED
    order = place(env, "buy", 1, time_in_force="gtc")
    assert order.time_in_force == "day"
    assert order.expires_at is not None  # Monday's close: the next session


# ================================================================ short selling
def test_short_then_cover_for_a_profit(env: Env) -> None:
    short = place(env, "short", 10)
    assert short.status == "filled"
    position = env.db.scalar(select(Position))
    assert position is not None and position.quantity == -10
    assert env.cash == D("100999.00")  # proceeds $1,000 - $1 commission

    p = env.trading.portfolio(env.db)
    assert p.short_collateral == D("1500.00")  # 150% of $1,000
    assert p.buying_power == D("99499.00")
    assert p.positions[0].side == "short"
    assert p.positions[0].market_value == D("-1000.00")

    env.provider.price = 90.0
    assert env.trading.portfolio(env.db).positions[0].unrealized_pnl == D("100.00")
    place(env, "cover", 10)
    cover = env.db.scalars(select(Transaction).order_by(Transaction.id)).all()[-1]
    assert cover.realized_pnl == D("99.00")  # $1,000 received - $900 paid - $1 commission
    assert env.db.scalar(select(Position)) is None
    assert env.cash == D("100098.00")


def test_shorting_needs_collateral(env: Env) -> None:
    # Cash after shorting V must stay >= 150% of V: 100,000 + V - 1 >= 1.5 V, so V < ~$200,000.
    with pytest.raises(OrderRejected, match="150%"):
        place(env, "short", 2100)
    assert place(env, "short", 1900).status == "filled"


@pytest.mark.parametrize(
    ("setup", "side", "qty", "message"),
    [
        (("short", 5), "buy", 1, "Use Cover"),
        (("buy", 5), "short", 1, "before shorting"),
        (("short", 5), "cover", 6, "cover at most 5"),
        (("short", 5), "sell", 1, "sell at most 0"),
    ],
)
def test_side_rules(env: Env, setup: tuple[str, int], side: str, qty: int, message: str) -> None:
    place(env, *setup)
    with pytest.raises(OrderRejected, match=message):
        place(env, side, qty)


def test_cover_cannot_overdraw_cash(env: Env) -> None:
    place(env, "short", 1000)  # cash $199,999
    env.provider.price = 250.0  # covering now costs $250,001
    with pytest.raises(OrderRejected, match="buying the shares back"):
        place(env, "cover", 1000)


# ================================================================ review fixes (PR #7)
def test_fills_need_a_quote_from_the_current_session(env: Env) -> None:
    # Regression: at 9:30 a cached quote from the previous close filled orders.
    env.provider.as_of = MARKET_OPEN - timedelta(days=3)  # Friday's close
    order = place(env, "buy", 1)
    assert order.status == "pending"  # waits for today's first quote
    env.trading.process_pending(env.db)
    assert order.status == "pending"

    env.provider.as_of = MARKET_OPEN
    env.provider.price = 110.0
    env.trading.process_pending(env.db)
    env.db.refresh(order)
    assert (order.status, order.fill_price) == ("filled", D("110.0000"))


def test_a_sale_cannot_leave_cash_negative(env: Env) -> None:
    # Regression: a $50 commission on a $38 sale left cash at -$12.
    env.trading.reset(env.db, D("1000"))
    env.trading.update_commission(env.db, D("50"))
    env.provider.price = 38.0
    place(env, "buy", 25)  # $950 + $50: cash is now $0
    assert env.cash == D("0.00")
    with pytest.raises(OrderRejected, match="commission"):
        place(env, "sell", 1)


def test_waiting_buys_cannot_push_buying_power_negative(env: Env) -> None:
    # Regression: the admission check skipped the 5% cushion the reservation adds.
    env.clock.now = MARKET_CLOSED
    with pytest.raises(OrderRejected, match="buying power"):
        place(env, "buy", 980)  # reserves 980 x $100 x 1.05 + $1 = $102,901
    place(env, "buy", 900)
    assert env.trading.buying_power(env.db) >= 0


def test_cost_basis_keeps_every_cent(env: Env) -> None:
    # Regression: a rounded average cost lost $0.02 here.
    env.trading.update_commission(env.db, D("0"))
    place(env, "buy", 500)
    env.provider.price = 100.02
    place(env, "buy", 1)
    env.provider.price = 100.0
    place(env, "sell", 501)
    sell = env.db.scalars(select(Transaction).order_by(Transaction.id)).all()[-1]
    assert sell.realized_pnl == D("-0.02")
    assert env.cash == D("99999.98")


def test_partial_sales_take_their_share_of_the_basis(env: Env) -> None:
    env.trading.update_commission(env.db, D("0"))
    place(env, "buy", 3)  # basis $300
    env.provider.price = 110.0
    place(env, "sell", 1)
    position = env.db.scalar(select(Position))
    assert position is not None and position.cost_basis == D("200.0000")


def test_day_change_counts_only_what_the_account_owned(env: Env) -> None:
    # Regression: buying at $110 after a $100 close showed a +$10 gain for the day.
    env.trading.update_commission(env.db, D("0"))
    env.provider.price = 110.0  # FakeProvider: previous close $109
    place(env, "buy", 1)
    p = env.trading.portfolio(env.db)
    assert p.day_change == D("0.00")
    assert p.day_change_complete


def test_day_change_for_a_position_held_since_yesterday(env: Env) -> None:
    env.clock.now = MARKET_OPEN - timedelta(days=3)  # bought on Friday
    env.trading.update_commission(env.db, D("0"))
    place(env, "buy", 10)  # Friday is a session; filled at $100
    env.clock.now = MARKET_OPEN
    env.provider.price = 105.0  # previous close $104
    assert env.trading.portfolio(env.db).day_change == D("10.00")  # 10 x ($105 - $104)


def test_deleted_watchlists_are_not_recreated_on_restart(env: Env) -> None:
    # Regression: seed() treated "no watchlists" as a first run.
    for w in env.db.scalars(select(Watchlist)).all():
        env.db.delete(w)
    env.db.commit()
    seed(env.db)
    assert env.db.scalars(select(Watchlist)).all() == []


def test_timestamps_come_back_as_utc(env: Env) -> None:
    # Regression: SQLite dropped the UTC offset, so browsers read times as local.
    order = place(env, "buy", 1)
    env.db.expire_all()
    fresh = env.db.get(Order, order.id)
    assert fresh is not None and fresh.created_at.utcoffset() == timedelta(0)
    assert OrderOut.model_validate(fresh).model_dump_json().count("Z") >= 2


# ================================================================ validation
@pytest.mark.parametrize(
    "kwargs",
    [
        {"type": "limit"},
        {"type": "stop"},
        {"type": "limit", "limit_price": D("1"), "stop_price": D("1")},
        {"type": "market", "limit_price": D("1")},
        {"type": "limit", "limit_price": D("-5")},
    ],
)
def test_order_validation(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        OrderIn(symbol="AAPL", side="buy", quantity=1, **kwargs)  # type: ignore[arg-type]
