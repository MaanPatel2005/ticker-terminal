"""Price alert and notification endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_alert_service
from app.db.session import get_db
from app.schemas.alerts import AlertIn, AlertOut, AlertUpdate, NotificationOut, NotificationsOut
from app.services.alerts import AlertService

router = APIRouter(tags=["alerts"])
Db = Annotated[Session, Depends(get_db)]
Alerts = Annotated[AlertService, Depends(get_alert_service)]


@router.get("/alerts")
def list_alerts(db: Db, service: Alerts) -> list[AlertOut]:
    return service.list(db)


@router.post("/alerts", status_code=201)
def create_alert(body: AlertIn, db: Db, service: Alerts) -> AlertOut:
    return service.create(db, body)


@router.patch("/alerts/{alert_id}")
def update_alert(alert_id: int, body: AlertUpdate, db: Db, service: Alerts) -> AlertOut:
    """Change the threshold, switch off, or re-arm (active: true) an alert."""
    return service.update(db, alert_id, body)


@router.delete("/alerts/{alert_id}", status_code=204)
def delete_alert(alert_id: int, db: Db, service: Alerts) -> None:
    service.delete(db, alert_id)


@router.get("/notifications")
def list_notifications(
    db: Db, service: Alerts, limit: Annotated[int, Query(ge=1, le=100)] = 30
) -> NotificationsOut:
    return service.notifications(db, limit)


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: int, db: Db, service: Alerts) -> NotificationOut:
    return service.mark_read(db, notification_id)


@router.post("/notifications/read-all")
def read_all_notifications(db: Db, service: Alerts) -> dict[str, int]:
    return {"marked": service.mark_all_read(db)}
