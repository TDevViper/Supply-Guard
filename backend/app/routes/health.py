from fastapi import APIRouter

from app.services.news_service import news_source
from app.services.nlp_service import ollama_status

router = APIRouter()


@router.get("/status")
def status():
    """What's powering the data right now (used by the UI to avoid over-claiming)."""
    return {"news_source": news_source(), "ai": ollama_status()}
