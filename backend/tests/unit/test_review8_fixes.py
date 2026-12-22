"""Regression tests for the Devin Review findings on PR #8."""

from decimal import Decimal

from sqlalchemy import select

from app.db.models import Order, Position
from tests.unit.test_order_types import place
from tests.unit.test_trading import Env

D = Decimal


def test_a_waiting_buy_cannot_fill_into_a_short() -> None:
    env = Env()
    buy = place(env, "buy", 10, type="limit", limit_price=D("90"), time_in_force="gtc")
    place(env, "short", 10)  # overtakes the waiting buy
    env.provider.price = 89.0
    env.trading.process_pending(env.db)
    env.db.refresh(buy)
    assert buy.status == "rejected"
    assert "cover it before buying" in (buy.reject_reason or "")
    position = env.db.scalar(select(Position))
    assert position is not None and position.quantity == -10  # untouched


def test_a_waiting_short_cannot_fill_into_a_long() -> None:
    env = Env()
    short = place(env, "short", 10, type="limit", limit_price=D("110"), time_in_force="gtc")
    place(env, "buy", 10)
    env.provider.price = 111.0
    env.trading.process_pending(env.db)
    env.db.refresh(short)
    assert short.status == "rejected"
    position = env.db.scalar(select(Position))
    assert position is not None and position.quantity == 10


def test_waiting_covers_count_the_collateral_they_release() -> None:
    env = Env()
    place(env, "short", 1000)  # cash $199,999, collateral $150,000
    assert env.trading.buying_power(env.db) == D("49999.00")
    order = place(env, "cover", 1000, type="limit", limit_price=D("90"), time_in_force="gtc")
    assert order.status == "pending"  # was rejected for needing $90,001 of buying power
    partial = Env()
    place(partial, "short", 1000)
    assert place(partial, "cover", 500, type="limit", limit_price=D("90")).status == "pending"


def test_quotes_without_a_trade_time_do_not_fill_orders() -> None:
    env = Env()
    env.provider.trade_time_known = False  # e.g. Yahoo omitted regularMarketTime
    order = place(env, "buy", 1)
    assert order.status == "pending"
    env.provider.trade_time_known = True
    env.trading.process_pending(env.db)
    env.db.refresh(order)
    assert order.status == "filled"


def test_sales_can_wait_even_when_buying_power_is_negative() -> None:
    env = Env()
    place(env, "buy", 100, symbol="AMZN")
    place(env, "short", 1300, symbol="MSFT")
    env.provider.price = 130.0  # the short moved against us
    assert env.trading.buying_power(env.db) < 0
    order = place(env, "sell", 10, symbol="AMZN", type="limit", limit_price=D("140"))
    assert order.status == "pending"  # raising cash must stay possible
    assert env.db.scalar(select(Order).where(Order.id == order.id)) is not None
