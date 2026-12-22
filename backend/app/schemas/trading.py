"""Request and response models for the paper account, orders, and watchlists."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

OrderSide = Literal["buy", "sell"]
OrderType = Literal["market"]
OrderStatus = Literal["pending", "filled", "cancelled", "rejected"]


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cash: Decimal
    starting_cash: Decimal
    commission: Decimal
    created_at: datetime
    reset_at: datetime | None


class AccountSettings(BaseModel):
    commission: Decimal = Field(ge=0, le=50, decimal_places=2)


class ResetRequest(BaseModel):
    starting_cash: Decimal = Field(
        default=Decimal("100000"), ge=1000, le=10_000_000, decimal_places=2
    )


class OrderIn(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z]{1,5}([.\-][A-Za-z]{1,2})?$")
    side: OrderSide
    type: OrderType = "market"
    quantity: int = Field(gt=0, le=1_000_000)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    side: OrderSide
    type: OrderType
    quantity: int
    status: OrderStatus
    reject_reason: str | None
    created_at: datetime
    filled_at: datetime | None
    fill_price: Decimal | None
    commission: Decimal | None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    symbol: str
    side: OrderSide
    quantity: int
    price: Decimal
    commission: Decimal
    realized_pnl: Decimal | None
    cash_after: Decimal
    executed_at: datetime


class PositionOut(BaseModel):
    symbol: str
    name: str | None
    quantity: int
    avg_cost: Decimal
    cost_basis: Decimal
    price: Decimal | None  # latest (delayed) price; None if unavailable
    market_value: Decimal | None
    unrealized_pnl: Decimal | None
    unrealized_pnl_percent: Decimal | None
    day_change: Decimal | None  # dollar change of the position today
    day_change_percent: Decimal | None


class PortfolioOut(BaseModel):
    cash: Decimal
    starting_cash: Decimal
    positions_value: Decimal
    equity: Decimal  # cash + positions
    total_return: Decimal  # equity - starting cash
    total_return_percent: Decimal
    day_change: Decimal
    realized_pnl: Decimal
    buying_power: Decimal  # cash minus cash reserved for queued buys
    positions: list[PositionOut]
    prices_as_of: datetime | None


class WatchlistIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class WatchlistItemIn(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z]{1,5}([.\-][A-Za-z]{1,2})?$")


class WatchlistOut(BaseModel):
    id: int
    name: str
    symbols: list[str]
