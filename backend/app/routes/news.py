from fastapi import APIRouter, Query

from app.models.event_model import NewsEvent
from app.services.risk_engine import DEFAULT_LIMIT, get_enriched_news

router = APIRouter()


@router.get("/news", response_model=list[NewsEvent])
def get_news(limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=100)):
    """Headlines enriched with AI risk classification (local Ollama, rule-based fallback)."""
    return get_enriched_news(limit)
