"""Price alerts and the notifications they create.

A background job checks active alerts every minute during regular trading
hours. Like order fills, it only trusts a quote that traded in the current
session, so an alert never fires on yesterday's close at the open. An alert
fires once, then switches off until you re-arm it.
"""

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.events import EventBus
from app.db.models import Alert, Notification
from app.schemas.alerts import AlertIn, AlertOut, AlertUpdate, NotificationOut, NotificationsOut
from app.schemas.market import Quote
from app.services.market_data import MarketDataService
from app.services.market_hours import current_session_open
from app.services.trading import NotFound, OrderRejected, to_decimal

MAX_ACTIVE = 100
NOTIFICATION_LIMIT = 30


def usd(value: Decimal) -> str:
    return f"${value:,.2f}"


def evaluate(alert: Alert, quote: Quote) -> Decimal | None:
    """The value that meets the alert's condition, or None if it is not met.

    Compared unrounded: rounding first could turn a 0.99995% move into 1.0000%
    and fire a 1% alert that was never reached. Rounded only for storage.
    """
    if alert.condition == "day_move":
        return day_move(alert.threshold, quote)
    price = Decimal(str(quote.price))
    met = price >= alert.threshold if alert.condition == "price_above" else price <= alert.threshold
    return to_decimal(quote.price) if met else None


def day_move(threshold: Decimal, quote: Quote) -> Decimal | None:
    """The day's percent move if it is at least `threshold` either way, else None.

    With a previous close, the move is checked from the prices themselves with
    exact decimals: |price - close| x 100 >= threshold x close. A percentage
    computed in floating point can land just below an exact threshold (a $62.00
    to $62.62 move gives 0.9999999999999959%). Without a previous close, the
    provider's percentage is the fallback.
    """
    if quote.previous_close:
        price = Decimal(str(quote.price))
        close = Decimal(str(quote.previous_close))
        change = price - close
        if abs(change) * 100 < threshold * close:
            return None
        return (change / close * 100).quantize(Decimal("0.0001"))
    move = Decimal(str(quote.change_percent))
    return to_decimal(float(move)) if abs(move) >= threshold else None


def describe(alert: Alert, value: Decimal) -> tuple[str, str]:
    """Title and message for a fired alert."""
    s = alert.symbol
    if alert.condition == "price_above":
        return (
            f"{s} is above {usd(alert.threshold)}",
            f"{s} traded at {usd(value)}, at or above your {usd(alert.threshold)} alert.",
        )
    if alert.condition == "price_below":
        return (
            f"{s} is below {usd(alert.threshold)}",
            f"{s} traded at {usd(value)}, at or below your {usd(alert.threshold)} alert.",
        )
    direction = "up" if value > 0 else "down"
    return (
        f"{s} is {direction} {abs(value):.2f}% today",
        f"{s} moved {abs(value):.2f}% since the previous close, past your "
        f"{alert.threshold:.2f}% alert.",
    )


class AlertService:
    def __init__(
        self,
        market: MarketDataService,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        events: EventBus | None = None,
    ) -> None:
        self._market = market
        self._clock = clock
        self._events = events
        self._lock = threading.Lock()  # one check at a time, so nothing fires twice

    # ---- alerts -------------------------------------------------------
    @staticmethod
    def list(db: Session) -> list[AlertOut]:
        alerts = db.scalars(
            select(Alert).order_by(Alert.active.desc(), Alert.created_at.desc(), Alert.id.desc())
        ).all()
        return [AlertOut.model_validate(a) for a in alerts]

    def create(self, db: Session, body: AlertIn) -> AlertOut:
        symbol = self._market.resolve(body.symbol)  # raises SymbolNotFound
        self._check_active_limit(db)
        alert = Alert(
            symbol=symbol,
            condition=body.condition,
            threshold=body.threshold,
            created_at=self._clock(),
        )
        db.add(alert)
        db.commit()
        return AlertOut.model_validate(alert)

    def update(self, db: Session, alert_id: int, body: AlertUpdate) -> AlertOut:
        alert = self._get(db, alert_id)
        if body.threshold is not None:
            if alert.condition == "day_move" and body.threshold > 100:
                raise OrderRejected("A daily move alert takes a percent between 0 and 100")
            alert.threshold = body.threshold
        if body.active is True and not alert.active:
            self._check_active_limit(db)
            # Re-arm: it can fire again the next time the condition is met.
            alert.active = True
            alert.triggered_at = None
            alert.trigger_value = None
        elif body.active is False:
            alert.active = False
        db.commit()
        return AlertOut.model_validate(alert)

    def delete(self, db: Session, alert_id: int) -> None:
        alert = self._get(db, alert_id)
        # Keep the alert's notifications, unlinked. Done here rather than relying on
        # the database's ON DELETE SET NULL, which SQLite only applies when foreign
        # keys are switched on for the connection.
        db.execute(
            update(Notification).where(Notification.alert_id == alert_id).values(alert_id=None)
        )
        db.delete(alert)
        db.commit()

    @staticmethod
    def _check_active_limit(db: Session) -> None:
        active = db.scalar(select(func.count()).select_from(Alert).where(Alert.active)) or 0
        if active >= MAX_ACTIVE:
            raise OrderRejected(f"You can have at most {MAX_ACTIVE} active alerts")

    @staticmethod
    def _get(db: Session, alert_id: int) -> Alert:
        alert = db.get(Alert, alert_id)
        if alert is None:
            raise NotFound(f"alert {alert_id} not found")
        return alert

    # ---- checking -----------------------------------------------------
    def check(self, db: Session) -> int:
        """Fire every active alert whose condition is met. Returns how many fired."""
        now = self._clock()
        session_open = current_session_open(now)
        if session_open is None:
            return 0  # prices only move during regular hours
        with self._lock:
            alerts = db.scalars(select(Alert).where(Alert.active)).all()
            if not alerts:
                return 0
            quotes = {q.symbol: q for q in self._market.quotes(sorted({a.symbol for a in alerts}))}
            fired = 0
            created: list[Notification] = []
            for alert in alerts:
                quote = quotes.get(alert.symbol)
                if (
                    quote is None
                    or quote.stale
                    or quote.traded_at is None
                    or quote.traded_at < session_open
                ):
                    continue  # no trusted price from today's session yet
                value = evaluate(alert, quote)
                if value is None:
                    continue
                # Fetching quotes takes time, and the alert may have been paused,
                # edited, or deleted meanwhile (from the web app, in another
                # session). Claim the firing only if the row is still exactly the
                # alert we evaluated; otherwise skip it.
                claimed = db.execute(
                    update(Alert)
                    .where(
                        Alert.id == alert.id,
                        Alert.active.is_(True),
                        Alert.condition == alert.condition,
                        Alert.threshold == alert.threshold,
                    )
                    .values(active=False, triggered_at=now, trigger_value=value)
                    .execution_options(synchronize_session=False)
                )
                if getattr(claimed, "rowcount", 0) != 1:
                    continue
                title, message = describe(alert, value)
                note = Notification(
                    alert_id=alert.id,
                    symbol=alert.symbol,
                    title=title,
                    message=message,
                    created_at=now,
                )
                db.add(note)
                created.append(note)
                fired += 1
            db.commit()
            # Tell open browsers right away (after the commit, so they can fetch it).
            if self._events is not None:
                for note in created:
                    self._events.publish(
                        {
                            "type": "notification",
                            "notification": NotificationOut.model_validate(note).model_dump(
                                mode="json"
                            ),
                        }
                    )
            return fired

    # ---- notifications ------------------------------------------------
    @staticmethod
    def notifications(db: Session, limit: int = NOTIFICATION_LIMIT) -> NotificationsOut:
        unread = db.scalar(
            select(func.count()).select_from(Notification).where(Notification.read_at.is_(None))
        )
        items = db.scalars(
            select(Notification)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        ).all()
        return NotificationsOut(
            unread=unread or 0, items=[NotificationOut.model_validate(n) for n in items]
        )

    def mark_read(self, db: Session, notification_id: int) -> NotificationOut:
        notification = db.get(Notification, notification_id)
        if notification is None:
            raise NotFound(f"notification {notification_id} not found")
        if notification.read_at is None:
            notification.read_at = self._clock()
            db.commit()
        return NotificationOut.model_validate(notification)

    def mark_all_read(self, db: Session) -> int:
        result = db.execute(
            update(Notification).where(Notification.read_at.is_(None)).values(read_at=self._clock())
        )
        db.commit()
        return int(getattr(result, "rowcount", 0) or 0)
