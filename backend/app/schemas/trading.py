"""Request and response models for the paper account, orders, and watchlists."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

OrderSide = Literal["buy", "sell", "short", "cover"]
OrderType = Literal["market", "limit", "stop"]
TimeInForce = Literal["day", "gtc"]
OrderStatus = Literal["pending", "filled", "cancelled", "rejected", "expired"]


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
    limit_price: Decimal | None = Field(default=None, gt=0, le=1_000_000, decimal_places=4)
    stop_price: Decimal | None = Field(default=None, gt=0, le=1_000_000, decimal_places=4)
    time_in_force: TimeInForce = "day"

    @model_validator(mode="after")
    def prices_match_type(self) -> "OrderIn":
        if self.type == "limit" and (self.limit_price is None or self.stop_price is not None):
            raise ValueError("A limit order needs a limit price (and no stop price)")
        if self.type == "stop" and (self.stop_price is None or self.limit_price is not None):
            raise ValueError("A stop order needs a stop price (and no limit price)")
        if self.type == "market" and (self.limit_price is not None or self.stop_price is not None):
            raise ValueError("A market order takes no limit or stop price")
        return self


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    side: OrderSide
    type: OrderType
    quantity: int
    limit_price: Decimal | None
    stop_price: Decimal | None
    time_in_force: TimeInForce
    status: OrderStatus
    reject_reason: str | None
    created_at: datetime
    expires_at: datetime | None
    triggered_at: datetime | None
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
    side: Literal["long", "short"]
    quantity: int  # negative for short positions
    avg_cost: Decimal
    cost_basis: Decimal
    price: Decimal | None  # latest (delayed) price; None if unavailable
    market_value: Decimal | None  # negative for short positions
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
    day_change: Decimal  # account value now minus at the previous close
    day_change_complete: bool  # False if a previous close was missing for some symbol
    realized_pnl: Decimal
    short_collateral: Decimal  # 150% of short market value, held back from buying power
    buying_power: Decimal  # cash - short collateral - cash reserved for waiting orders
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


class PerformancePoint(BaseModel):
    date: date
    equity: Decimal
    account_return: Decimal  # percent since the start
    benchmark_return: Decimal | None  # SPY percent over the same period


class PerformanceOut(BaseModel):
    benchmark: str  # "SPY"
    start: datetime  # when the account was created or last reset
    starting_cash: Decimal
    points: list[PerformancePoint]  # one per trading day, plus today
    account_return: Decimal
    benchmark_return: Decimal | None
