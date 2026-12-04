from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.models.event_model import ChangesResponse, TrendResponse
from app.services.trend_service import get_changes, get_trend

router = APIRouter()


@router.get("/trend", response_model=TrendResponse)
def trend(days: int = Query(default=7, ge=1, le=90, description="Number of days of history")):
    """Daily event risk counts over the requested window."""
    return get_trend(days=days)


@router.get("/changes", response_model=ChangesResponse)
def changes(since: Optional[str] = Query(default=None, description="ISO-8601 UTC timestamp")):
    """Regions whose risk level changed and new high-risk events since `since`."""
    try:
        return get_changes(since=since)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
