"""Stock screener endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_screener_service
from app.db.session import get_db
from app.schemas.screener import (
    SavedScreenIn,
    SavedScreenOut,
    ScreenerQuery,
    ScreenerResult,
    ScreenerStatus,
)
from app.services.screener import ScreenerService

router = APIRouter(prefix="/screener", tags=["screener"])
Db = Annotated[Session, Depends(get_db)]
Screener = Annotated[ScreenerService, Depends(get_screener_service)]


@router.get("/status")
def get_status(db: Db, service: Screener) -> ScreenerStatus:
    return service.status(db)


@router.post("/refresh", status_code=202)
def refresh(db: Db, service: Screener) -> ScreenerStatus:
    """Rebuild the screener data now (about a minute), in the background."""
    service.refresh()
    return service.status(db)


@router.post("/query")
def run_query(body: ScreenerQuery, db: Db, service: Screener) -> ScreenerResult:
    return service.query(db, body)


@router.get("/sectors")
def get_sectors(db: Db, service: Screener) -> list[str]:
    return service.sectors(db)


@router.get("/saved")
def list_saved(db: Db, service: Screener) -> list[SavedScreenOut]:
    return service.saved(db)


@router.post("/saved", status_code=201)
def save_screen(body: SavedScreenIn, db: Db, service: Screener) -> SavedScreenOut:
    return service.save(db, body)


@router.delete("/saved/{screen_id}", status_code=204)
def delete_screen(screen_id: int, db: Db, service: Screener) -> None:
    service.delete_saved(db, screen_id)
