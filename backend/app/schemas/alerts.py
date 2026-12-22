"""Request and response models for price alerts and notifications."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

AlertCondition = Literal["price_above", "price_below", "day_move"]


class AlertIn(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z]{1,5}([.\-][A-Za-z]{1,2})?$")
    condition: AlertCondition
    # A price in dollars, or a percent for day_move (5 means a 5% move either way).
    threshold: Decimal = Field(gt=0, le=1_000_000, decimal_places=4)

    @model_validator(mode="after")
    def sensible_percent(self) -> "AlertIn":
        if self.condition == "day_move" and self.threshold > 100:
            raise ValueError("A daily move alert takes a percent between 0 and 100")
        return self


class AlertUpdate(BaseModel):
    active: bool | None = None  # true re-arms a fired alert
    threshold: Decimal | None = Field(default=None, gt=0, le=1_000_000, decimal_places=4)


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    condition: AlertCondition
    threshold: Decimal
    active: bool
    created_at: datetime
    triggered_at: datetime | None
    trigger_value: Decimal | None  # the price (or % move) that fired it


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    alert_id: int | None
    symbol: str
    title: str
    message: str
    created_at: datetime
    read_at: datetime | None


class NotificationsOut(BaseModel):
    unread: int
    items: list[NotificationOut]
