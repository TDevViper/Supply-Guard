from fastapi import APIRouter, Query

from app.models.event_model import RiskResult
from app.services.risk_engine import DEFAULT_LIMIT, calculate_risk

router = APIRouter()


@router.get("/risk", response_model=list[RiskResult])
def get_risk(limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=500, description="Headlines to process")):
    """Highest-risk event per country, with counts and a 0-100 pressure score."""
    return calculate_risk(limit=limit)
