"""Database tables for the paper-trading account and watchlists.

Single user for now: there is exactly one account (id 1). Adding users later
means adding a user_id column to these tables.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.db.types import Money, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "account"

    id: Mapped[int] = mapped_column(primary_key=True)
    cash: Mapped[Decimal] = mapped_column(Money)
    starting_cash: Mapped[Decimal] = mapped_column(Money)
    commission: Mapped[Decimal] = mapped_column(Money)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    reset_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)


class Position(Base):
    __tablename__ = "position"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    quantity: Mapped[int] = mapped_column(Integer)  # negative = short
    # Total cost of the shares held (long), or total proceeds received (short),
    # excluding commissions. Stored in full so no cents are lost to rounding;
    # the average per share is derived from it for display.
    cost_basis: Mapped[Decimal] = mapped_column(Money)
    opened_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Order(Base):
    __tablename__ = "orders"  # "order" is a reserved word in SQL

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(12), index=True)
    side: Mapped[str] = mapped_column(String(8))  # buy | sell | short | cover
    type: Mapped[str] = mapped_column(String(8))  # market | limit | stop
    quantity: Mapped[int] = mapped_column(Integer)
    limit_price: Mapped[Decimal | None] = mapped_column(Money, default=None)
    stop_price: Mapped[Decimal | None] = mapped_column(Money, default=None)
    time_in_force: Mapped[str] = mapped_column(String(4), default="day")  # day | gtc
    # pending | filled | cancelled | rejected | expired
    status: Mapped[str] = mapped_column(String(10), index=True)
    reject_reason: Mapped[str | None] = mapped_column(String(200), default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # Day orders expire at the close of the session they were meant for.
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    # When a stop order's stop price was reached and it became a market order.
    triggered_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    filled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    fill_price: Mapped[Decimal | None] = mapped_column(Money, default=None)
    commission: Mapped[Decimal | None] = mapped_column(Money, default=None)


class Transaction(Base):
    __tablename__ = "transaction"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    symbol: Mapped[str] = mapped_column(String(12), index=True)
    side: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Money)
    commission: Mapped[Decimal] = mapped_column(Money)
    realized_pnl: Mapped[Decimal | None] = mapped_column(Money, default=None)  # sells only
    cash_after: Mapped[Decimal] = mapped_column(Money)
    executed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Watchlist(Base):
    __tablename__ = "watchlist"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    items: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="watchlist",
        cascade="all, delete-orphan",
        order_by="WatchlistItem.id",
    )


class WatchlistItem(Base):
    __tablename__ = "watchlist_item"
    __table_args__ = (UniqueConstraint("watchlist_id", "symbol"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    watchlist_id: Mapped[int] = mapped_column(ForeignKey("watchlist.id", ondelete="CASCADE"))
    symbol: Mapped[str] = mapped_column(String(12))
    added_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    watchlist: Mapped[Watchlist] = relationship(back_populates="items")


class EquitySnapshot(Base):
    """The account's value at the close of one trading day (Phase 4c).

    Recorded by a background job a few minutes after each close. The SPY close
    is stored alongside so the account can be compared with the market.
    """

    __tablename__ = "equity_snapshot"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, unique=True, index=True)
    equity: Mapped[Decimal] = mapped_column(Money)
    cash: Mapped[Decimal] = mapped_column(Money)
    positions_value: Mapped[Decimal] = mapped_column(Money)
    benchmark_close: Mapped[Decimal | None] = mapped_column(Money, default=None)  # SPY
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ScreenerRow(Base):
    """One S&P 500 stock's screening data, rebuilt by the nightly screener job.

    Unlike account money, these are measurements used only for filtering and
    sorting, so plain floats are fine and let the database filter and sort fast.
    Percent fields are percents (1.5 means 1.5%). None means "not available".
    """

    __tablename__ = "screener_row"

    symbol: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    sector: Mapped[str] = mapped_column(String(60), index=True)
    price: Mapped[float] = mapped_column(Float)
    market_cap: Mapped[float | None] = mapped_column(Float, index=True)
    pe_ratio: Mapped[float | None] = mapped_column(Float)
    forward_pe: Mapped[float | None] = mapped_column(Float)
    dividend_yield: Mapped[float | None] = mapped_column(Float)
    beta: Mapped[float | None] = mapped_column(Float)
    avg_volume: Mapped[float | None] = mapped_column(Float)
    change_1d: Mapped[float | None] = mapped_column(Float)
    change_1w: Mapped[float | None] = mapped_column(Float)
    change_1m: Mapped[float | None] = mapped_column(Float)
    change_3m: Mapped[float | None] = mapped_column(Float)
    change_ytd: Mapped[float | None] = mapped_column(Float)
    change_1y: Mapped[float | None] = mapped_column(Float)
    high_52w: Mapped[float | None] = mapped_column(Float)
    low_52w: Mapped[float | None] = mapped_column(Float)
    from_high: Mapped[float | None] = mapped_column(Float)  # % below the 52-week high (<= 0)
    as_of: Mapped[datetime] = mapped_column(UTCDateTime)


class SavedScreen(Base):
    """A named set of screener filters."""

    __tablename__ = "saved_screen"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    filters: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Alert(Base):
    """A price alert. Fires once when its condition is met, then switches off."""

    __tablename__ = "alert"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(12), index=True)
    # price_above | price_below | day_move (absolute % change since the previous close)
    condition: Mapped[str] = mapped_column(String(16))
    threshold: Mapped[Decimal] = mapped_column(Money)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    triggered_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    trigger_value: Mapped[Decimal | None] = mapped_column(Money, default=None)


class Notification(Base):
    """A message for the bell in the top bar (from a fired alert)."""

    __tablename__ = "notification"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Kept when the alert is deleted, so the history stays readable.
    alert_id: Mapped[int | None] = mapped_column(
        ForeignKey("alert.id", ondelete="SET NULL"), default=None
    )
    symbol: Mapped[str] = mapped_column(String(12))
    title: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)


class JobStatus(Base):
    """Shared state of a long-running job (the screener build), one row per job.

    Lives in the database so every process sees the same status: the worker
    runs scheduled builds, the API serves the page and its Refresh button. A
    build must claim the row first, so two processes never build at once.
    """

    __tablename__ = "job_status"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    running: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    last_error: Mapped[str | None] = mapped_column(String(300), default=None)
    # Who holds the claim. A build that ran past STALE_CLAIM and was taken over
    # no longer matches, so it may not publish rows or mark the job finished.
    token: Mapped[str | None] = mapped_column(String(32), default=None)


class AppMeta(Base):
    """Facts about the database itself, as key/value pairs.

    `data_provider` records whether this database holds a live or a demo (fake
    data) account, so the app refuses to mix them: fake prices must never fill
    real paper orders or fire real alerts.
    """

    __tablename__ = "app_meta"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
